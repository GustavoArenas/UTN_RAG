import json

import pymupdf
import yaml

from jarvis.ingestion.extraction_report import main, select_documents
from jarvis.ingestion.inventory import sha256_of


def _pdf(path):
    doc = pymupdf.open()
    for n in range(1, 4):
        page = doc.new_page()
        page.insert_text((72, 30), "Cabecera repetida")
        page.insert_text((72, 100), f"{n} Seccion")
        page.insert_text((72, 130), f"Contenido de la seccion {n}.")
    doc.set_toc([[1, f"{n} Seccion", n] for n in range(1, 4)])
    doc.save(path)
    doc.close()


def _corpus(path, entries):
    path.write_text(yaml.safe_dump({"documents": entries}), encoding="utf-8")


def test_only_approved_documents_are_selected(tmp_path):
    corpus = tmp_path / "c.yaml"
    _corpus(corpus, [
        {"document_id": "a", "file": "a.pdf", "status": "approved_local"},
        {"document_id": "b", "file": "b.pdf", "status": "pending_review"},
        {"document_id": "c", "file": "c.pdf", "status": "quarantined"},
    ])
    assert [d["document_id"] for d in select_documents(corpus)] == ["a"]


def test_main_writes_json_and_deterministic_report(tmp_path):
    manuals = tmp_path / "manuals"
    manuals.mkdir()
    _pdf(manuals / "a.pdf")
    corpus = tmp_path / "c.yaml"
    _corpus(corpus, [{"document_id": "a", "file": "a.pdf",
                      "sha256": sha256_of(manuals / "a.pdf"), "status": "approved_local"}])
    staging, report = tmp_path / "staging", tmp_path / "out" / "extraccion.md"

    main(manuals, corpus, staging, report)
    first = report.read_text(encoding="utf-8")
    main(manuals, corpus, staging, report)

    assert report.read_text(encoding="utf-8") == first
    data = json.loads((staging / "a.json").read_text(encoding="utf-8"))
    assert data["document_id"] == "a" and data["page_count"] == 3
    assert [s["title"] for s in data["segments"]] == ["1 Seccion", "2 Seccion", "3 Seccion"]
    assert "### a" in first


def test_hash_mismatch_is_reported_not_hidden(tmp_path):
    manuals = tmp_path / "manuals"
    manuals.mkdir()
    _pdf(manuals / "a.pdf")
    corpus = tmp_path / "c.yaml"
    _corpus(corpus, [{"document_id": "a", "file": "a.pdf", "sha256": "0" * 64,
                      "status": "approved_local"}])
    staging, report = tmp_path / "staging", tmp_path / "extraccion.md"

    main(manuals, corpus, staging, report)

    assert "Documentos con error" in report.read_text(encoding="utf-8")
    assert not (staging / "a.json").exists()
