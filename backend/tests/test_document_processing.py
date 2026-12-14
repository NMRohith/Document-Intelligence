from pathlib import Path

import pymupdf
import pytest

from app.services import document_processing
from app.services.document_processing import (
    PART_SIZE,
    ProcessingError,
    read_document,
    split_into_chunks,
    split_text,
    table_to_text,
)
from tests.test_documents import make_docx


def test_pdf_table_keeps_rows_and_columns(tmp_path: Path) -> None:
    rows = [("Region", "Sales"), ("North", "120"), ("South", "95")]
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 60), "Sales report")
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                box = pymupdf.Rect(72 + c * 100, 100 + r * 25, 172 + c * 100, 125 + r * 25)
                page.draw_rect(box)
                page.insert_text((box.x0 + 5, box.y0 + 16), value)
        path = tmp_path / "table.pdf"
        pdf.save(path)

    [text] = read_document(path).pages

    assert "Sales report" in text
    assert "Table: Region: North, Sales: 120. Region: South, Sales: 95." in text


def test_pdf_is_still_read_when_table_detection_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(page) -> None:
        raise RuntimeError("bug")

    monkeypatch.setattr(pymupdf.Page, "find_tables", fail)
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Cats are mammals.")
        pdf.save(tmp_path / "a.pdf")

    assert "Cats are mammals." in read_document(tmp_path / "a.pdf").pages[0]


def test_word_document_keeps_text_and_tables_in_order(tmp_path: Path) -> None:
    path = tmp_path / "report.docx"
    path.write_bytes(make_docx())

    [text] = read_document(path).pages

    assert text.splitlines() == [
        "Sales report",
        "Table: Region: North, Sales: 120. Region: South, Sales: 95.",
        "End of report",
    ]


def test_word_document_that_unzips_to_something_huge_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(document_processing, "MAX_UNZIPPED_SIZE", 100)
    path = tmp_path / "bomb.docx"
    path.write_bytes(make_docx())

    with pytest.raises(ProcessingError, match="too large"):
        read_document(path)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_text_files_in_common_encodings(tmp_path: Path, encoding: str) -> None:
    path = tmp_path / "notes.txt"
    path.write_bytes("Café costs £5".encode(encoding))

    assert read_document(path).pages == ["Café costs £5\n"]


def test_long_text_is_cut_into_numbered_parts(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("\n".join(f"Paragraph {n} " + "x" * 500 for n in range(20)), encoding="utf-8")

    parts = read_document(path).pages

    assert len(parts) > 1
    assert all(len(part) <= PART_SIZE + 10 for part in parts)
    assert sum(part.count("Paragraph") for part in parts) == 20


def test_table_with_empty_cells_and_no_header_name() -> None:
    rows = [["", "Sales"], ["North", None], ["South", "9\n5"], [None, ""]]
    assert table_to_text(rows) == "Table: North. South, Sales: 9 5."


def test_box_around_text_is_not_a_table() -> None:
    assert table_to_text([["Just a note in a box"]]) == "Just a note in a box"


def test_short_text_is_one_piece() -> None:
    assert split_text("hello   big\nworld", chunk_size=100, overlap=20) == ["hello big world"]


def test_empty_text_gives_no_pieces() -> None:
    assert split_text("  \n ", chunk_size=100, overlap=20) == []


def test_long_text_is_split_between_words_with_overlap() -> None:
    words = [f"word{number}" for number in range(200)]

    pieces = split_text(" ".join(words), chunk_size=100, overlap=30)

    assert all(len(piece) <= 100 for piece in pieces)
    assert set(" ".join(pieces).split()) == set(words)  # nothing lost, no word cut in half
    for current, following in zip(pieces, pieces[1:]):
        assert following.split()[0] in current.split()  # neighbours overlap


def test_text_without_spaces_still_finishes() -> None:
    pieces = split_text("x" * 1000, chunk_size=100, overlap=20)

    assert all(len(piece) <= 100 for piece in pieces)
    assert len(pieces) > 1


def test_overlap_must_be_smaller_than_chunk_size() -> None:
    with pytest.raises(ValueError):
        split_text("hello", chunk_size=100, overlap=100)


def test_chunks_keep_their_page_number() -> None:
    chunks = split_into_chunks(["first page", "", "third page"], chunk_size=100, overlap=20)

    assert [(c.index, c.page, c.text) for c in chunks] == [
        (0, 1, "first page"),
        (1, 3, "third page"),
    ]
