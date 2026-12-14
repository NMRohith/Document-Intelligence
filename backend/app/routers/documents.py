"""HTTP endpoints for documents. Each user has their own folder: uploads/<user id>/."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi import Path as PathParam
from fastapi.responses import FileResponse
from google.genai.errors import ServerError

from app import config
from app.auth import UserId
from app.schemas import Chunk, DocumentInfo
from app.services import (
    document_processing,
    embeddings,
    image_reading,
    storage,
    users,
    vector_store,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# IDs are 32 hex characters. Anything else is rejected before it reaches the disk.
DocumentId = Annotated[str, PathParam(pattern="^[0-9a-f]{32}$")]


def user_folder(user_id: str) -> Path:
    return config.UPLOAD_DIR / user_id


def check_upload_limits(user_id: str) -> None:
    if len(storage.list_documents(user_folder(user_id))) >= config.MAX_DOCUMENTS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"You can keep up to {config.MAX_DOCUMENTS} documents. Delete one to add another.",
        )
    if users.uploads_today(user_id) >= config.DAILY_UPLOAD_LIMIT:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You can upload {config.DAILY_UPLOAD_LIMIT} files a day. Please come back tomorrow.",
        )


# Plain `def` (not `async def`): FastAPI runs these in a worker thread,
# so the blocking file work doesn't freeze the server.
@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_document(file: Annotated[UploadFile, File()], user_id: UserId) -> DocumentInfo:
    """Save a document, split its text into chunks and make them searchable."""
    check_upload_limits(user_id)
    try:
        info = storage.save_file(
            file.file,
            file.filename or "",
            upload_dir=user_folder(user_id),
            max_bytes=config.MAX_UPLOAD_SIZE_BYTES,
        )
    except storage.FileTooLargeError as error:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(error)) from error
    except storage.InvalidFileError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    except OSError as error:
        logger.exception("Could not save upload %r", file.filename)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not save the file. Please try again."
        ) from error

    users.count_upload(user_id)
    try:
        info = process_document(user_id, info)
    except document_processing.ProcessingError as error:
        storage.delete_document(info.id, user_folder(user_id))
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    except Exception as error:
        logger.exception("Could not process %r", file.filename)
        storage.delete_document(info.id, user_folder(user_id))
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not process the document. Please try again."
        ) from error

    try:
        return index_document(user_id, info)
    except Exception:
        # Gemini or Pinecone failed (no internet, quota used up, ...). Keep the document:
        # it comes back with indexed=False and can be indexed later.
        logger.exception("Could not index %s", info.filename)
        return info


def process_document(user_id: str, info: DocumentInfo) -> DocumentInfo:
    """Saved file -> text and pictures per page -> chunks -> saved to disk."""
    folder = user_folder(user_id)
    content = document_processing.read_document(
        storage.get_file_path(info.id, info.filename, folder)
    )
    pages = content.pages
    info.skipped_images = content.skipped_pictures

    # A scanned page becomes normal page text. Any other picture gets a chunk of its own,
    # holding its description and the number of the saved picture.
    image_chunks: list[Chunk] = []
    texts = image_reading.read_pictures(content.pictures)
    for picture, text in zip(content.pictures, texts, strict=True):
        if text is None:
            info.skipped_images += 1
        elif picture.is_scan:
            pages[picture.page - 1] += "\n" + text
        elif text:
            number = len(image_chunks)
            storage.get_image_path(info.id, number, folder).write_bytes(picture.jpeg)
            image_chunks.append(
                Chunk(index=0, page=picture.page, text=f"Image: {text}", image=number)
            )
    info.image_count = len(image_chunks)

    chunks = document_processing.split_into_chunks(pages, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
    for chunk in image_chunks:
        chunk.index = len(chunks)
        chunks.append(chunk)
    if not chunks:
        raise document_processing.ProcessingError(
            "The images in this document could not be read right now. Please try again in a minute."
            if info.skipped_images
            else "No text found. The document seems to be empty."
        )
    if len(chunks) > config.MAX_CHUNKS:
        raise document_processing.ProcessingError(
            "This document has too much text. Please split it into smaller files."
        )
    info.page_count = len(pages)
    info.chunk_count = len(chunks)
    storage.save_document(info, chunks, folder)
    logger.info("Processed %s: %d pages, %d chunks", info.filename, len(pages), len(chunks))
    return info


def index_document(user_id: str, info: DocumentInfo) -> DocumentInfo:
    """Chunks -> Gemini embeddings -> Pinecone."""
    chunks = storage.load_chunks(info.id, user_folder(user_id)) or []
    vectors = embeddings.embed_chunks([chunk.text for chunk in chunks])
    vector_store.save_chunks(user_id, info, chunks, vectors)

    indexed_info = info.model_copy(update={"indexed": True})
    storage.save_document(indexed_info, chunks, user_folder(user_id))
    logger.info("Indexed %s: %d vectors", info.filename, len(vectors))
    return indexed_info


@router.post("/{document_id}/index")
def index_existing_document(document_id: DocumentId, user_id: UserId) -> DocumentInfo:
    """Index a document that isn't searchable yet."""
    info = storage.load_document(document_id, user_folder(user_id))
    if info is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    if info.indexed:  # nothing to do, so don't spend Gemini quota
        return info
    try:
        return index_document(user_id, info)
    except ServerError as error:
        logger.warning("Gemini is unavailable: %s", error)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Gemini is busy right now. Please try again in a minute.",
        ) from error
    except Exception as error:
        logger.exception("Could not index %s", info.filename)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Could not index the document. Check your API keys, quota and internet connection.",
        ) from error


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: DocumentId, user_id: UserId) -> None:
    """Delete a document from Pinecone and from disk."""
    info = storage.load_document(document_id, user_folder(user_id))
    if info is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    try:
        # Pinecone first: if it fails, the document stays listed and can be deleted again.
        # The other way round, a deleted document could keep showing up in answers.
        vector_store.delete_chunks(user_id, info)
    except Exception as error:
        logger.exception("Could not delete the vectors of %s", info.filename)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Could not delete the document from Pinecone. Nothing was deleted; please try again.",
        ) from error
    storage.delete_document(document_id, user_folder(user_id))
    logger.info("Deleted %s", info.filename)


@router.get("")
def get_documents(user_id: UserId) -> list[DocumentInfo]:
    return storage.list_documents(user_folder(user_id))


@router.get("/{document_id}/chunks")
def get_document_chunks(document_id: DocumentId, user_id: UserId) -> list[Chunk]:
    chunks = storage.load_chunks(document_id, user_folder(user_id))
    if chunks is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return chunks


@router.get("/{document_id}/images/{number}")
def get_document_image(
    document_id: DocumentId, number: Annotated[int, PathParam(ge=0)], user_id: UserId
) -> FileResponse:
    path = storage.get_image_path(document_id, number, user_folder(user_id))
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found.")
    return FileResponse(path, media_type="image/jpeg")
