"""Turns text into vectors with Gemini.

An embedding is a list of numbers that represents the meaning of a text. Texts with
similar meanings get similar vectors, which is what makes searching by meaning possible.
"""

from functools import lru_cache

from google import genai
from google.genai import types

from app import config

BATCH_SIZE = 100  # the most texts Gemini accepts in one request


@lru_cache  # create the client once, on first use
def get_client() -> genai.Client:
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing from backend/.env")
    return genai.Client(
        api_key=config.GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=30_000,  # milliseconds, per attempt
            retry_options=types.HttpRetryOptions(attempts=3),
        ),
    )


def embed_chunks(texts: list[str]) -> list[list[float]]:
    """Return one vector per chunk, in the same order."""
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        vectors.extend(_embed(texts[start : start + BATCH_SIZE], "RETRIEVAL_DOCUMENT"))
    return vectors


def embed_question(question: str) -> list[float]:
    return _embed([question], "RETRIEVAL_QUERY")[0]


def _embed(texts: list[str], task_type: str) -> list[list[float]]:
    # task_type tells Gemini whether a text is a passage or a question, so that
    # a question's vector lands near the passages that answer it.
    response = get_client().models.embed_content(
        model=config.EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=config.EMBEDDING_DIMENSIONS,
        ),
    )
    return [embedding.values for embedding in response.embeddings]
