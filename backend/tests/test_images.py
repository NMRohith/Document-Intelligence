"""Tests for pictures and scanned pages. Gemini is replaced with a fake."""

import io
from pathlib import Path

import docx
import pymupdf
import pytest

from app.services import document_processing, image_reading
from app.services.document_processing import read_document
from tests.test_documents import (  # noqa: F401  (the fixtures apply to these tests too)
    client,
    saved_vectors,
    temp_upload_dir,
    upload,
)


def make_picture(width: int = 300, height: int = 200) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height))
    pixmap.clear_with(200)
    return pixmap.tobytes("png")


def make_pdf(text: str, *areas: pymupdf.Rect, pages: int = 1, rotate: int = 0) -> bytes:
    with pymupdf.open() as pdf:
        for _ in range(pages):
            page = pdf.new_page()
            page.insert_text((72, 60), text)
            for area in areas:
                page.insert_image(area, stream=make_picture(), keep_proportion=False)
            page.set_rotation(rotate)
        return pdf.tobytes()


PICTURE = pymupdf.Rect(72, 100, 372, 300)
FULL_PAGE = pymupdf.Rect(0, 0, 595, 842)
TEXT = "A normal page with enough text."


def read(tmp_path: Path, data: bytes, name: str = "a.pdf"):
    (tmp_path / name).write_bytes(data)
    return read_document(tmp_path / name)


@pytest.fixture
def gemini_reads(monkeypatch: pytest.MonkeyPatch):
    """Choose what Gemini "sees" in every picture. An exception means that Gemini fails."""

    def use(answer: str | Exception) -> None:
        def fake(batch) -> list[str]:
            if isinstance(answer, Exception):
                raise answer
            return [answer] * len(batch)

        monkeypatch.setattr(image_reading, "ask_gemini", fake)

    return use


@pytest.mark.parametrize(("rotate", "size"), [(0, (625, 417)), (90, (417, 625))])
def test_finds_a_picture_in_a_pdf(tmp_path: Path, rotate: int, size: tuple[int, int]) -> None:
    content = read(tmp_path, make_pdf(TEXT, PICTURE, rotate=rotate))

    [picture] = content.pictures
    assert (picture.page, picture.is_scan) == (1, False)
    image = pymupdf.Pixmap(picture.jpeg)
    assert (image.width, image.height) == pytest.approx(size, abs=2)  # 300x200 pt, 150 dpi


def test_ignores_icons_and_page_backgrounds(tmp_path: Path) -> None:
    icon = pymupdf.Rect(10, 10, 40, 40)
    assert read(tmp_path, make_pdf(TEXT, icon, FULL_PAGE)).pictures == []


def test_page_without_text_is_a_scan(tmp_path: Path) -> None:
    content = read(tmp_path, make_pdf("", FULL_PAGE))
    assert [picture.is_scan for picture in content.pictures] == [True]


def test_pictures_over_the_limit_are_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(document_processing, "MAX_PICTURES", 2)
    content = read(tmp_path, make_pdf(TEXT, PICTURE, pages=5))
    assert (len(content.pictures), content.skipped_pictures) == (2, 3)


def test_finds_pictures_in_a_word_document(tmp_path: Path) -> None:
    document = docx.Document()
    for number in range(8):
        document.add_paragraph(f"Paragraph {number} " + "x" * 900)
    document.add_picture(io.BytesIO(make_picture()))
    file = io.BytesIO()
    document.save(file)

    content = read(tmp_path, file.getvalue(), "a.docx")

    assert [picture.page for picture in content.pictures] == [len(content.pages)]  # the last part


def test_picture_is_searchable_and_can_be_shown(gemini_reads, saved_vectors) -> None:  # noqa: F811
    gemini_reads("A bar chart of sales.")

    document = upload("report.pdf", make_pdf(TEXT, PICTURE)).json()

    assert (document["image_count"], document["skipped_images"]) == (1, 0)
    url = f"/api/documents/{document['id']}"
    chunks = client.get(f"{url}/chunks").json()
    assert chunks[1] == {"index": 1, "page": 1, "text": "Image: A bar chart of sales.", "image": 0}
    assert len(saved_vectors) == 2

    shown = client.get(f"{url}/images/0")
    assert shown.headers["content-type"] == "image/jpeg"
    assert shown.content.startswith(b"\xff\xd8")  # a real JPEG file
    assert client.get(f"{url}/images/1").status_code == 404
    assert client.get(f"{url}/images/-1").status_code == 422


def test_scanned_page_becomes_normal_text(gemini_reads) -> None:
    gemini_reads("The contract ends in May.")
    document = upload("scan.pdf", make_pdf("", FULL_PAGE)).json()

    [chunk] = client.get(f"/api/documents/{document['id']}/chunks").json()
    assert (chunk["text"], chunk["image"]) == ("The contract ends in May.", None)
    assert document["image_count"] == 0


def test_decoration_is_left_out(gemini_reads) -> None:
    gemini_reads("")
    document = upload("a.pdf", make_pdf(TEXT, PICTURE)).json()
    assert (document["image_count"], document["skipped_images"]) == (0, 0)


def test_document_is_kept_when_gemini_cannot_read_its_pictures(gemini_reads) -> None:
    gemini_reads(ConnectionError("busy"))
    document = upload("a.pdf", make_pdf(TEXT, PICTURE)).json()
    assert (document["chunk_count"], document["skipped_images"]) == (1, 1)


def test_scan_that_could_not_be_read_is_refused(
    gemini_reads, temp_upload_dir: Path  # noqa: F811
) -> None:
    gemini_reads(ConnectionError("busy"))
    response = upload("scan.pdf", make_pdf("", FULL_PAGE))
    assert response.status_code == 400
    assert "try again in a minute" in response.json()["detail"]
    assert list(temp_upload_dir.iterdir()) == []


def test_deleting_a_document_deletes_its_pictures(
    gemini_reads, temp_upload_dir: Path  # noqa: F811
) -> None:
    gemini_reads("A chart.")
    document = upload("a.pdf", make_pdf(TEXT, PICTURE)).json()
    assert len(list(temp_upload_dir.glob("*.jpg"))) == 1
    client.delete(f"/api/documents/{document['id']}")
    assert list(temp_upload_dir.iterdir()) == []