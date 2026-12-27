import pymupdf
import pytest

from jarvis.ingestion.page_stats import PdfReadError, compute_page_stats


def _make_pdf(path, texts):
    """Crea un PDF sintético con una página por cada texto ('' = página en blanco)."""
    doc = pymupdf.open()
    for text in texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


def test_counts_pages_and_non_blank_chars(tmp_path):
    pdf = _make_pdf(tmp_path / "a.pdf", ["AT+QMTOPEN abre una conexion MQTT con el servidor"])
    stats = compute_page_stats(pdf)
    assert stats.page_count == 1
    assert stats.pages[0].page_number == 1
    assert stats.pages[0].char_count == len("AT+QMTOPENabreunaconexionMQTTconelservidor")


def test_flags_low_text_pages_with_one_based_numbers(tmp_path):
    long_text = "Texto suficientemente largo para superar el umbral minimo de caracteres"
    pdf = _make_pdf(tmp_path / "b.pdf", [long_text, "", long_text, "corto"])
    stats = compute_page_stats(pdf)
    assert stats.page_count == 4
    assert stats.low_text_pages == (2, 4)


def test_threshold_is_configurable(tmp_path):
    pdf = _make_pdf(tmp_path / "c.pdf", ["corto"])
    assert compute_page_stats(pdf, min_chars=3).low_text_pages == ()
    assert compute_page_stats(pdf, min_chars=100).low_text_pages == (1,)


def test_unreadable_file_raises_typed_error(tmp_path):
    bad = tmp_path / "roto.pdf"
    bad.write_bytes(b"esto no es un pdf")
    with pytest.raises(PdfReadError):
        compute_page_stats(bad)


def test_missing_file_raises_typed_error(tmp_path):
    with pytest.raises(PdfReadError):
        compute_page_stats(tmp_path / "no_existe.pdf")
