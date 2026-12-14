"""Stores chunk vectors in Pinecone and searches them.

Each user has their own namespace: a separate section of the index. A search only ever looks
inside one namespace, so an answer can never contain another user's documents.
"""

from functools import lru_cache

from pinecone import Pinecone, ServerlessSpec
from pinecone.exceptions import NotFoundException

from app import config
from app.schemas import Chunk, DocumentInfo, RetrievedChunk

BATCH_SIZE = 100
DELETE_BATCH_SIZE = 1000  # the most IDs Pinecone accepts in one delete request


@lru_cache  # connect once, on first use
def get_index():
    if not config.PINECONE_API_KEY:
        raise RuntimeError("PINECONE_API_KEY is missing from backend/.env")
    client = Pinecone(api_key=config.PINECONE_API_KEY)
    if not client.has_index(config.PINECONE_INDEX):
        client.create_index(
            name=config.PINECONE_INDEX,
            dimension=config.EMBEDDING_DIMENSIONS,
            metric="cosine",  # compares the direction of vectors, i.e. their meaning
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    return client.Index(config.PINECONE_INDEX)


def user_namespace(user_id: str) -> str:
    return f"user-{user_id}"


def save_chunks(
    user_id: str, doc: DocumentInfo, chunks: list[Chunk], vectors: list[list[float]]
) -> None:
    """Store each chunk's vector, plus the details needed to cite it later.

    IDs are predictable (<document id>#<chunk number>), so indexing a document again
    overwrites its vectors instead of duplicating them.
    """
    records = [
        {
            "id": f"{doc.id}#{chunk.index}",
            "values": vector,
            "metadata": {
                "document_id": doc.id,
                "filename": doc.filename,
                "page": chunk.page,
                "chunk_index": chunk.index,
                "text": chunk.text,
                # Pinecone can't store None, so only pictures get this field.
                **({} if chunk.image is None else {"image": chunk.image}),
            },
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    for start in range(0, len(records), BATCH_SIZE):
        get_index().upsert(
            vectors=records[start : start + BATCH_SIZE],
            namespace=user_namespace(user_id),
        )


def delete_chunks(user_id: str, doc: DocumentInfo) -> None:
    """Remove a document's vectors. IDs that don't exist are simply ignored by Pinecone."""
    ids = [f"{doc.id}#{index}" for index in range(doc.chunk_count)]
    for start in range(0, len(ids), DELETE_BATCH_SIZE):
        try:
            get_index().delete(
                ids=ids[start : start + DELETE_BATCH_SIZE],
                namespace=user_namespace(user_id),
            )
        except NotFoundException:
            return  # the namespace doesn't exist yet, so there is nothing to delete


def search(user_id: str, question_vector: list[float]) -> list[RetrievedChunk]:
    """Return the user's chunks closest in meaning to the question, best match first."""
    result = get_index().query(
        vector=question_vector,
        top_k=config.TOP_K,
        namespace=user_namespace(user_id),
        include_metadata=True,
    )
    return [
        RetrievedChunk(
            number=number,
            document_id=match.metadata["document_id"],
            filename=match.metadata["filename"],
            page=int(match.metadata["page"]),  # Pinecone returns all numbers as floats
            chunk_index=int(match.metadata["chunk_index"]),
            text=match.metadata["text"],
            image=match.metadata.get("image"),
            score=match.score,
            relevant=match.score >= config.MIN_RELEVANCE,
        )
        for number, match in enumerate(result.matches, start=1)
    ]
