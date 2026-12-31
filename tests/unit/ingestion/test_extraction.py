import pymupdf
import pytest

from jarvis.ingestion.extraction import ExtractionError, extract_document
from jarvis.ingestion.inventory import sha256_of

HEADER = "NB-IoT Module Series"


def _make_pdf(path, pages, toc):
    """pages: lista de listas de (y, texto). Cada página recibe encabezado y pie sintéticos."""
    doc = pymupdf.open()
    for n, items in enumerate(pages, start=1):
        page = doc.new_page()
        page.insert_text((72, 30), HEADER)
        page.insert_text((72, 820), f"Manual sintetico {n} / {len(pages)}")
        for y, text in items:
            page.insert_text((72, y), text)
    if toc:
        doc.set_toc(toc)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def sample_pdf(tmp_path):
    pages = [
        [(100, "Contents"), (130, "1 Intro ........ 2")],
        [(100, "1 Intro"), (130, "Texto de la introduccion."), (400, "1.1 Definiciones"), (430, "Un termino.")],
        [(100, "2 Comandos"), (130, "AT+QMTOPEN abre una conexion.")],
        [(100, "2.1 AT+QMTCONN"), (130, "Conecta con el broker.")],
    ]
    toc = [
        [1, "Contents", 1],
        [1, "1 Intro", 2],
        [2, "1.1 Definiciones", 2],
        [1, "2 Comandos", 3],
        [2, "2.1 AT+QMTCONN", 4],
    ]
    return _make_pdf(tmp_path / "doc.pdf", pages, toc)


def test_segments_follow_toc_with_section_path(sample_pdf):
    result = extract_document(sample_pdf, "doc")
    by_title = {s.title: s for s in result.segments}
    assert [s.title for s in result.segments] == [
        "Contents", "1 Intro", "1.1 Definiciones", "2 Comandos", "2.1 AT+QMTCONN"
    ]
    assert by_title["2.1 AT+QMTCONN"].section_path == ("2 Comandos", "2.1 AT+QMTCONN")
    assert by_title["1 Intro"].section_path == ("1 Intro",)


def test_two_headings_on_same_page_are_split(sample_pdf):
    by_title = {s.title: s for s in extract_document(sample_pdf, "doc").segments}
    assert "Texto de la introduccion." in by_title["1 Intro"].text
    assert "Un termino." not in by_title["1 Intro"].text
    assert "Un termino." in by_title["1.1 Definiciones"].text


def test_identifier_stays_in_its_own_section(sample_pdf):
    by_title = {s.title: s for s in extract_document(sample_pdf, "doc").segments}
    assert "AT+QMTOPEN" in by_title["2 Comandos"].text
    assert "AT+QMTOPEN" not in by_title["2.1 AT+QMTCONN"].text


def test_repeated_header_and_footer_are_removed(sample_pdf):
    result = extract_document(sample_pdf, "doc")
    all_text = "\n".join(s.text for s in result.segments)
    assert HEADER not in all_text
    assert "Manual sintetico" not in all_text
    assert result.removed_margin_blocks == 8  # 4 páginas x (encabezado + pie)


def test_toc_sections_are_flagged_not_dropped(sample_pdf):
    by_title = {s.title: s for s in extract_document(sample_pdf, "doc").segments}
    assert by_title["Contents"].kind == "toc"
    assert by_title["1 Intro"].kind == "content"


def test_block_pages_align_with_text_blocks(sample_pdf):
    for seg in extract_document(sample_pdf, "doc").segments:
        assert len(seg.block_pages) == len(seg.text.split("\n\n"))
        assert min(seg.block_pages) == seg.page_start and max(seg.block_pages) == seg.page_end


def test_page_ranges_are_one_based(sample_pdf):
    by_title = {s.title: s for s in extract_document(sample_pdf, "doc").segments}
    assert (by_title["2 Comandos"].page_start, by_title["2 Comandos"].page_end) == (3, 3)


def test_heading_split_across_two_lines_is_still_located(tmp_path):
    full = "7.10. AT+QRHPLMNS Enable or Disable HPLMN and Higher Priority PLMN Searching"
    pdf = _make_pdf(
        tmp_path / "w.pdf",
        [[(100, "7.10. AT+QRHPLMNS Enable or Disable HPLMN and Higher Priority"),
          (160, "PLMN Searching"), (200, "Cuerpo de la seccion.")]],
        [[1, full, 1]],
    )
    seg = next(s for s in extract_document(pdf, "w").segments if s.kind == "content")
    assert seg.heading_located is True
    assert "Cuerpo de la seccion." in seg.text


def test_heading_whose_number_is_not_text_is_still_located(tmp_path):
    pdf = _make_pdf(
        tmp_path / "u.pdf",
        [[(100, "AT Command Introduction"), (140, "Cuerpo sin numero en el titulo.")]],
        [[1, "3.1. AT Command Introduction", 1]],
    )
    seg = next(s for s in extract_document(pdf, "u").segments if s.kind == "content")
    assert seg.heading_located is True
    assert seg.title == "3.1. AT Command Introduction"  # el título conserva el número del marcador
    assert "Cuerpo sin numero" in seg.text


def test_placeholder_split_by_line_break_is_rejoined():
    from jarvis.ingestion.extraction import _clean_block_text

    assert _clean_block_text("AT+QMTOPEN=<id>,<h\nost_name>,<port>") == "AT+QMTOPEN=<id>,<host_name>,<port>"


def test_clean_text_does_not_merge_unrelated_angle_brackets():
    from jarvis.ingestion.extraction import _clean_block_text

    assert _clean_block_text("AT+QCOAPSEND=<id>,<\nmethod/rspcode>") == "AT+QCOAPSEND=<id>,<method/rspcode>"
    assert _clean_block_text("<CR>\n<LF>") == "<CR>\n<LF>"
    assert _clean_block_text("si a <b\ny luego c> sigue") == "si a <b\ny luego c> sigue"


def test_short_block_does_not_match_a_longer_heading(tmp_path):
    pdf = _make_pdf(
        tmp_path / "s.pdf",
        [[(100, "1 Intro"), (130, "texto")]],
        [[1, "1 Introduccion al sistema de comandos", 1]],
    )
    seg = next(s for s in extract_document(pdf, "s").segments if s.kind == "content")
    assert seg.heading_located is False  # "1 intro" es demasiado corto para contar como comienzo del título


def test_missing_heading_is_flagged_not_hidden(tmp_path):
    pdf = _make_pdf(
        tmp_path / "x.pdf",
        [[(100, "1 Intro"), (130, "texto")], [(100, "otro texto sin el titulo esperado")]],
        [[1, "1 Intro", 1], [1, "2 Fantasma", 2]],
    )
    result = extract_document(pdf, "x")
    ghost = next(s for s in result.segments if s.title == "2 Fantasma")
    assert ghost.heading_located is False
    assert any("2 Fantasma" in w for w in result.warnings)


def test_pdf_without_bookmarks_warns_and_keeps_text(tmp_path):
    pdf = _make_pdf(tmp_path / "n.pdf", [[(100, "texto suelto")]], None)
    result = extract_document(pdf, "n")
    assert any("sin marcadores" in w or "no tiene marcadores" in w for w in result.warnings)
    assert "texto suelto" in "\n".join(s.text for s in result.segments)


def test_hash_mismatch_is_rejected(sample_pdf):
    with pytest.raises(ExtractionError):
        extract_document(sample_pdf, "doc", expected_sha256="0" * 64)
    assert extract_document(sample_pdf, "doc", expected_sha256=sha256_of(sample_pdf)).page_count == 4


def test_unreadable_or_missing_file_raises(tmp_path):
    bad = tmp_path / "roto.pdf"
    bad.write_bytes(b"no es pdf")
    with pytest.raises(ExtractionError):
        extract_document(bad, "roto")
    with pytest.raises(ExtractionError):
        extract_document(tmp_path / "no_existe.pdf", "x")
