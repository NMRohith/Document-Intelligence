"""Reads documents: file -> text and pictures per page -> chunks of text.

PDFs have real pages. Word and text files don't store page numbers, so their text is cut
into "parts" of about 3000 characters, which are used like pages in the citations.
"""

import io
import logging
import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import docx
import pymupdf

from app.schemas import Chunk

logger = logging.getLogger(__name__)

PART_SIZE = 3000  # characters
MAX_PICTURES = 20  # per document, because reading pictures uses Gemini quota
MIN_PICTURE_SIZE = 60  # points (about 2 cm); anything smaller is likely a logo or an icon
MAX_PICTURE_PIXELS = 2000  # longest side of the copy we keep
MAX_UNZIPPED_SIZE = 200 * 1024 * 1024  # a .docx is a zip file; a tiny one can hide a huge one

# PyMuPDF is not thread-safe, and FastAPI runs our endpoints in several threads,
# so only one PDF is read at a time.
_pdf_lock = threading.Lock()


class ProcessingError(Exception):
    """The document could not be read, or it contains no text."""


@dataclass
class Picture:
    page: int
    jpeg: bytes
    is_scan: bool = False  # True: a whole scanned page. False: a picture on a page.


@dataclass
class DocumentContent:
    pages: list[str]  # the text of each page (or part); pages[0] is page 1
    pictures: list[Picture] = field(default_factory=list)
    skipped_pictures: int = 0  # over the limit, or in a format we can't open

    def add_picture(self, page_number: int, source: pymupdf.Page, area=None, is_scan=False) -> None:
        if len(self.pictures) >= MAX_PICTURES:
            self.skipped_pictures += 1
            return
        self.pictures.append(Picture(page_number, draw_jpeg(source, area), is_scan))


def read_document(path: Path) -> DocumentContent:
    # Open from memory, not from the path: if a PDF is damaged, PyMuPDF keeps the file
    # open, and Windows then refuses to delete it.
    data = path.read_bytes()
    if path.suffix == ".pdf":
        return read_pdf(data)
    if path.suffix == ".docx":
        return read_docx(data)
    return DocumentContent(split_into_parts(read_text(data)))


def read_pdf(data: bytes) -> DocumentContent:
    content = DocumentContent(pages=[])
    with _pdf_lock:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise ProcessingError("This PDF is password-protected.")
                for number, page in enumerate(pdf, start=1):
                    # The tables are added after the normal text, which contains them too but
                    # without rows and columns. Nothing is lost if a table isn't recognised.
                    content.pages.append("\n".join([page.get_text(), *read_pdf_tables(page)]))
                    find_pdf_pictures(page, number, content)
        except (RuntimeError, ValueError) as error:  # what PyMuPDF raises for broken files
            raise ProcessingError("This PDF is damaged and could not be read.") from error
    return content


def find_pdf_pictures(page: pymupdf.Page, number: int, content: DocumentContent) -> None:
    """Add the pictures on a page, or the whole page if it is a scan."""
    page.remove_rotation()  # so that picture positions match what is drawn
    images = page.get_image_info()
    if images and len(page.get_text().strip()) < 20:  # a picture of a page, without real text
        content.add_picture(number, page, is_scan=True)
        return

    areas: list[pymupdf.Rect] = []
    for image in images:
        area = pymupdf.Rect(image["bbox"]) & page.rect
        is_small = min(area.width, area.height) < MIN_PICTURE_SIZE
        is_background = area.get_area() > 0.8 * page.rect.get_area()
        if not (is_small or is_background or area in areas):
            areas.append(area)
            content.add_picture(number, page, area)


def draw_jpeg(page: pymupdf.Page, area: pymupdf.Rect | None = None) -> bytes:
    """Take a "screenshot" of a page or a part of it."""
    area = area or page.rect
    zoom = min(150 / 72, MAX_PICTURE_PIXELS / max(area.width, area.height))  # at most 150 dpi
    return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=area).tobytes("jpeg", 85)


def read_pdf_tables(page: pymupdf.Page) -> list[str]:
    """Find the tables on a page. PyMuPDF recognises them by their lines."""
    try:
        return [table_to_text(table.extract()) for table in page.find_tables().tables]
    except Exception:
        logger.exception("Could not read the tables on a page")
        return []  # the normal text of the page is still used


def read_docx(data: bytes) -> DocumentContent:
    """Read the paragraphs, tables and pictures of a Word document, in order."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as files:
            if sum(file.file_size for file in files.infolist()) > MAX_UNZIPPED_SIZE:
                raise ProcessingError("This Word document is too large to read.")
        document = docx.Document(io.BytesIO(data))
        blocks: list[str] = []
        pictures: list[tuple[int, bytes]] = []  # (which block it is in, the image file)
        for block in document.iter_inner_content():
            if isinstance(block, docx.table.Table):
                blocks.append(table_to_text([[c.text for c in row.cells] for row in block.rows]))
            else:
                blocks.append(block.text)
            for image_id in block._element.xpath(".//a:blip/@r:embed"):
                pictures.append((len(blocks) - 1, document.part.related_parts[image_id].blob))
    except ProcessingError:
        raise
    except Exception as error:  # python-docx raises many different errors for broken files
        raise ProcessingError("This Word document is damaged and could not be read.") from error

    content = DocumentContent(split_into_parts(blocks))
    part_numbers = number_parts(blocks)
    for block_index, image in pictures:
        add_docx_picture(image, part_numbers[block_index], content)
    return content


def add_docx_picture(image: bytes, part_number: int, content: DocumentContent) -> None:
    try:
        with _pdf_lock, pymupdf.open(stream=image) as opened:  # an image opens as one page
            page = opened[0]
            if min(page.rect.width, page.rect.height) >= MIN_PICTURE_SIZE:
                content.add_picture(part_number, page)
    except Exception as error:  # for example .emf, an old Windows drawing format
        logger.info("Skipped a picture: %s", error)
        content.skipped_pictures += 1


def read_text(data: bytes) -> list[str]:
    """Return the lines of a text file."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):  # marks a UTF-16 file
        text = data.decode("utf-16", errors="replace")
    elif b"\x00" in data:  # never found in normal text
        raise ProcessingError("This file does not contain readable text.")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")  # older Windows text files
    return text.splitlines()


def table_to_text(rows: list[list[str | None]]) -> str:
    """Write each row as a sentence that repeats the column names.

        Region | Sales
        North  | 120      ->   "Table: Region: North, Sales: 120."

    Every row then makes sense on its own, even if the table is split into two chunks.
    """
    cleaned = [[" ".join((cell or "").split()) for cell in row] for row in rows]
    if len(cleaned) < 2 or len(cleaned[0]) < 2:  # a box around some text, not a real table
        return "\n".join(" ".join(row) for row in cleaned)

    names = cleaned[0]
    sentences = []
    for row in cleaned[1:]:
        cells = [
            f"{name}: {value}" if name else value
            for name, value in zip(names, row)
            if value
        ]
        if cells:
            sentences.append(", ".join(cells) + ".")
    return "Table: " + " ".join(sentences or [", ".join(names)])


def number_parts(blocks: list[str]) -> list[int]:
    """Give each paragraph a part number. A new part starts after about PART_SIZE characters."""
    numbers: list[int] = []
    part, size = 1, 0
    for block in blocks:
        if size and size + len(block) > PART_SIZE:
            part, size = part + 1, 0
        size += len(block) + 1
        numbers.append(part)
    return numbers


def split_into_parts(blocks: list[str]) -> list[str]:
    """Join paragraphs into parts, never cutting a paragraph in half."""
    numbers = number_parts(blocks)
    parts = [""] * (numbers[-1] if numbers else 1)
    for number, block in zip(numbers, blocks):
        parts[number - 1] += block + "\n"
    return parts


def page_word(filename: str) -> str:
    return "page" if filename.lower().endswith(".pdf") else "part"


def split_into_chunks(pages: list[str], chunk_size: int, overlap: int) -> list[Chunk]:
    """Split each page separately, so every chunk belongs to exactly one page."""
    chunks: list[Chunk] = []
    for page_number, page_text in enumerate(pages, start=1):
        for text in split_text(page_text, chunk_size, overlap):
            chunks.append(Chunk(index=len(chunks), page=page_number, text=text))
    return chunks


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into pieces of at most `chunk_size` characters, cutting between words.

    Neighbouring pieces share about `overlap` characters, so a sentence that falls on
    a cut still appears with some context around it.
    """
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    text = " ".join(text.split())  # collapse line breaks and repeated spaces
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            # Move the cut back to the last space. Searching only past the overlap
            # guarantees that the next piece starts further along than this one.
            last_space = text.rfind(" ", start + overlap + 1, end + 1)
            if last_space != -1:
                end = last_space

        pieces.append(text[start:end].strip())
        if end == len(text):
            break

        # Step back by the overlap, then forward to the start of a word.
        start = end - overlap
        next_space = text.find(" ", start, end)
        if next_space != -1:
            start = next_space + 1
    return pieces
