import hashlib

import pytest

from jarvis.ingestion.inventory import detect_type, find_duplicates, scan_directory, sha256_of


def _write(path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_sha256_matches_hashlib(tmp_path):
    f = _write(tmp_path / "a.bin", b"hola")
    assert sha256_of(f) == hashlib.sha256(b"hola").hexdigest()


def test_detect_type_uses_content_not_extension(tmp_path):
    fake_pdf = _write(tmp_path / "falso.pdf", b"no es un pdf")
    real_pdf = _write(tmp_path / "real.dat", b"%PDF-1.7 ...")
    office = _write(tmp_path / "doc.docx", b"PK\x03\x04resto")
    assert detect_type(fake_pdf) == "unknown"
    assert detect_type(real_pdf) == "pdf"
    assert detect_type(office) == "zip_container"


def test_scan_is_sorted_and_relative_posix(tmp_path):
    _write(tmp_path / "b.pdf", b"%PDF-b")
    _write(tmp_path / "sub" / "a.pdf", b"%PDF-a")
    records = scan_directory(tmp_path)
    assert [r.relative_path for r in records] == ["b.pdf", "sub/a.pdf"]
    assert records[0].extension == "pdf"
    assert records[0].size_bytes == len(b"%PDF-b")


def test_scan_skips_hidden_entries(tmp_path):
    _write(tmp_path / ".oculto" / "x.pdf", b"%PDF-x")
    _write(tmp_path / ".gitkeep", b"")
    _write(tmp_path / "ok.pdf", b"%PDF-ok")
    assert [r.relative_path for r in scan_directory(tmp_path)] == ["ok.pdf"]


def test_scan_missing_directory_raises(tmp_path):
    with pytest.raises(NotADirectoryError):
        scan_directory(tmp_path / "no_existe")


def test_empty_directory_gives_empty_list(tmp_path):
    assert scan_directory(tmp_path) == []
    assert find_duplicates([]) == []


def test_duplicates_group_identical_bytes_with_stable_canonical(tmp_path):
    _write(tmp_path / "z_copia.pdf", b"%PDF-igual")
    _write(tmp_path / "a_original.pdf", b"%PDF-igual")
    _write(tmp_path / "otro.pdf", b"%PDF-distinto")
    groups = find_duplicates(scan_directory(tmp_path))
    assert len(groups) == 1
    assert groups[0].canonical == "a_original.pdf"
    assert groups[0].aliases == ("z_copia.pdf",)


def test_same_name_different_content_is_not_duplicate(tmp_path):
    _write(tmp_path / "x" / "doc.pdf", b"%PDF-1")
    _write(tmp_path / "y" / "doc.pdf", b"%PDF-2")
    assert find_duplicates(scan_directory(tmp_path)) == []
