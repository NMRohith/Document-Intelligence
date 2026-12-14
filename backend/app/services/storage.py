"""Saves and loads documents on local disk.

Each user has a folder, uploads/<user id>/. Each document in it gets a random ID and is
stored as a few files:
    <id>.pdf           the file itself (or .docx, .txt, .md)
    <id>.json          its details (original name, size, page count, ...)
    <id>.chunks.json   its text, split into chunks
    <id>.image0.jpg    its pictures, numbered from 0

Using the ID as the file name (instead of the user's file name) avoids clashes
between files with the same name and blocks path tricks like "../../evil.pdf".
"""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from pydantic import TypeAdapter

from app.schemas import Chunk, DocumentInfo

logger = logging.getLogger(__name__)

# The allowed file types, and the bytes that every real file of that type starts with.
# Plain text has no such mark; document_processing.py checks it when reading.
SIGNATURES = {".pdf": b"%PDF-", ".docx": b"PK\x03\x04", ".txt": b"", ".md": b""}
COPY_SIZE = 1024 * 1024  # copy 1 MB at a time so large files don't fill memory

chunk_list = TypeAdapter(list[Chunk])  # converts list[Chunk] to and from JSON


class InvalidFileError(Exception):
    """The upload is not an acceptable document."""


class FileTooLargeError(Exception):
    """The upload is bigger than the allowed size."""


def save_file(
    file: BinaryIO, original_filename: str, upload_dir: Path, max_bytes: int
) -> DocumentInfo:
    """Check the upload and write it to disk."""
    # Keep only the name part, dropping any folders a client might send.
    filename = original_filename.replace("\\", "/").split("/")[-1].strip()
    extension = Path(filename).suffix.lower()
    if extension not in SIGNATURES:
        raise InvalidFileError("Only PDF, Word (.docx), .txt and .md files are allowed.")

    # Don't trust the extension alone: check the file's first bytes.
    signature = SIGNATURES[extension]
    header = file.read(len(signature))
    if header != signature:
        raise InvalidFileError(f"This file is not a valid {extension} file.")

    upload_dir.mkdir(parents=True, exist_ok=True)
    document_id = uuid.uuid4().hex
    path = get_file_path(document_id, filename, upload_dir)

    size = 0
    try:
        with path.open("wb") as out:
            data = header or file.read(COPY_SIZE)
            while data:
                size += len(data)
                if size > max_bytes:
                    max_mb = max_bytes // (1024 * 1024)
                    raise FileTooLargeError(f"File is too large. The limit is {max_mb} MB.")
                out.write(data)
                data = file.read(COPY_SIZE)
    except Exception:
        path.unlink(missing_ok=True)  # never leave half-written files behind
        raise

    logger.info("Saved %s as %s (%d bytes)", filename, path.name, size)
    return DocumentInfo(
        id=document_id,
        filename=filename,
        size_bytes=size,
        uploaded_at=datetime.now(UTC),
    )


def save_document(info: DocumentInfo, chunks: list[Chunk], upload_dir: Path) -> None:
    """Save the chunks and details. A document is listed only once its details exist."""
    chunks_path = upload_dir / f"{info.id}.chunks.json"
    chunks_path.write_bytes(chunk_list.dump_json(chunks, indent=2))
    info_path = upload_dir / f"{info.id}.json"
    info_path.write_text(info.model_dump_json(indent=2), encoding="utf-8")


def load_document(document_id: str, upload_dir: Path) -> DocumentInfo | None:
    path = upload_dir / f"{document_id}.json"
    if not path.exists():
        return None
    return DocumentInfo.model_validate_json(path.read_bytes())


def list_documents(upload_dir: Path) -> list[DocumentInfo]:
    """Return all documents, newest first."""
    documents = [
        DocumentInfo.model_validate_json(path.read_bytes())
        for path in upload_dir.glob("*.json")
        if not path.name.endswith(".chunks.json")
    ]
    return sorted(documents, key=lambda doc: doc.uploaded_at, reverse=True)


def load_chunks(document_id: str, upload_dir: Path) -> list[Chunk] | None:
    """Return a document's chunks, or None if there are none saved for this ID."""
    path = upload_dir / f"{document_id}.chunks.json"
    if not path.exists():
        return None
    return chunk_list.validate_json(path.read_bytes())


def delete_document(document_id: str, upload_dir: Path) -> None:
    """Remove every file belonging to a document."""
    for path in upload_dir.glob(f"{document_id}.*"):
        path.unlink(missing_ok=True)


def get_image_path(document_id: str, number: int, upload_dir: Path) -> Path:
    return upload_dir / f"{document_id}.image{number}.jpg"


def get_file_path(document_id: str, filename: str, upload_dir: Path) -> Path:
    return upload_dir / f"{document_id}{Path(filename).suffix.lower()}"
