import pymupdf
import yaml

from jarvis.ingestion.inventory_report import check_pilot, main
from jarvis.ingestion.inventory import scan_directory


def _pdf(path, text):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def _corpus(path, entries):
    path.write_text(yaml.safe_dump({"documents": entries}), encoding="utf-8")


def test_check_pilot_detects_ok_changed_and_missing(tmp_path):
    _pdf(tmp_path / "a.pdf", "contenido del documento A con texto suficiente para pasar")
    _pdf(tmp_path / "b.pdf", "contenido del documento B con texto suficiente para pasar")
    records = scan_directory(tmp_path)
    by_name = {r.relative_path: r.sha256 for r in records}
    pilot = [
        {"document_id": "a", "file": "a.pdf", "sha256": by_name["a.pdf"]},
        {"document_id": "b", "file": "b.pdf", "sha256": "0" * 64},
        {"document_id": "c", "file": "c.pdf", "sha256": "1" * 64},
    ]
    results = {c.document_id: c.result for c in check_pilot(pilot, records)}
    assert results == {"a": "ok", "b": "hash distinto", "c": "no encontrado"}


def test_main_writes_deterministic_report(tmp_path):
    manuals = tmp_path / "manuals"
    manuals.mkdir()
    _pdf(manuals / "x.pdf", "texto de ejemplo suficientemente largo para no ser marcado como corto")
    (manuals / "x_copia.pdf").write_bytes((manuals / "x.pdf").read_bytes())
    sha = scan_directory(manuals)[0].sha256
    corpus = tmp_path / "corpus.yaml"
    _corpus(corpus, [{"document_id": "x", "file": "x.pdf", "sha256": sha}])

    out = tmp_path / "out" / "inventario.md"
    main(manuals, corpus, out)
    first = out.read_text(encoding="utf-8")
    main(manuals, corpus, out)

    assert out.read_text(encoding="utf-8") == first  # sin marcas de tiempo
    assert "Archivos: 2 (1 contenidos distintos" in first
    assert "duplicado de x.pdf" in first
    assert "| x | x.pdf | ok |" in first
