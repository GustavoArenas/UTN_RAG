import pytest

from jarvis.ingestion.chunk_store import FileChunkStore, UnknownParentError, write_chunked
from jarvis.ingestion.chunking import approx_token_count, chunk_document, extract_identifiers
from jarvis.ingestion.extraction import ExtractedDocument, Segment
from jarvis.settings import ChunkingConfig

CFG = ChunkingConfig(
    strategy="structural_recursive_parent_child",
    parent_target_tokens=200,
    child_target_tokens=50,
    child_overlap_tokens=10,
)


def _seg(index, title, body_blocks, pages, kind="content", level=1, path=None):
    blocks = [title, *body_blocks]
    return Segment(
        index=index, kind=kind, title=title, level=level,
        section_path=tuple(path or [title]),
        page_start=min(pages), page_end=max(pages),
        text="\n\n".join(blocks), heading_located=True, block_pages=tuple(pages),
    )


def _doc(segments):
    return ExtractedDocument(
        document_id="d", source_file="d.pdf", source_sha256="0" * 64, page_count=9,
        segments=tuple(segments), removed_margin_blocks=0, margin_signatures=(),
    )


def _line(n):  # ~11 tokens por línea
    return f"Linea {n:03d} del parametro de ejemplo con texto."


def test_small_section_gives_one_parent_and_one_child_with_same_text():
    doc = _doc([_seg(0, "2.1 AT+QMTCONN Conecta", ["Conecta con el broker MQTT usando el cliente."], [3, 3])])
    out = chunk_document(doc, version="1.2", cfg=CFG)
    assert len(out.parents) == 1 and len(out.children) == 1
    assert out.children[0].text == out.parents[0].text
    assert out.parents[0].page_start == 3 and out.parents[0].version == "1.2"


def test_children_never_cross_parents_and_respect_size():
    body = ["\n".join(_line(i) for i in range(30))]  # un bloque largo de ~330 tokens
    doc = _doc([_seg(0, "3.1 AT+QX Largo", body, [1, 2])])
    out = chunk_document(doc, version="1", cfg=CFG)
    parent_text = {p.parent_id: p.text for p in out.parents}
    assert len(out.children) > 1
    for c in out.children:
        assert c.text in parent_text[c.parent_id]
        assert approx_token_count(c.text) <= CFG.child_target_tokens


def test_locate_finds_pieces_in_order_and_fails_loudly():
    from jarvis.ingestion.chunking import ChunkingError, _locate

    assert _locate("abc def abc", ["abc", "def", "abc"]) == [(0, 3), (4, 7), (8, 11)]
    with pytest.raises(ChunkingError):
        _locate("abc def", ["zzz"])


def test_child_offsets_survive_token_based_overlap_with_repeated_lines():
    # Líneas repetidas + solapamiento medido en tokens: el caso que rompía add_start_index.
    body = ["\n".join("Linea repetida del parametro de ejemplo con texto." for _ in range(40))]
    out = chunk_document(_doc([_seg(0, "9.1 AT+QZ Repetido", body, [1, 1])]), version="1", cfg=CFG)
    assert len(out.children) > 2
    assert all(c.text.strip() for c in out.children)
    assert all(c.text in out.parents[0].text for c in out.children)


def test_title_is_not_left_alone_as_a_child():
    body = ["\n".join(_line(i) for i in range(30))]
    doc = _doc([_seg(0, "4.1 AT+CEREG Estado de registro", body, [1, 1])])
    first = chunk_document(doc, version="1", cfg=CFG).children[0]
    assert first.text.startswith("4.1 AT+CEREG Estado de registro")
    assert "Linea 000" in first.text  # el título viaja junto con contenido


def test_title_is_not_left_alone_as_a_parent_when_first_body_block_is_huge():
    body = ["\n".join(_line(i) for i in range(30))]  # un solo bloque de ~330 tokens > padre objetivo (200)
    out = chunk_document(_doc([_seg(0, "8.1 AT+QY Enorme", body, [1, 1])]), version="1", cfg=CFG)
    assert len(out.parents) == 1
    assert "Linea 000" in out.parents[0].text
    assert any("supera el tamaño objetivo" in w for w in out.warnings)  # se avisa, no se oculta


def test_oversized_section_is_split_into_parents_that_repeat_the_title():
    blocks = ["\n".join(_line(i) for i in range(j * 8, j * 8 + 8)) for j in range(6)]  # 6 bloques de ~90 tokens
    doc = _doc([_seg(0, "5.4 AT+CGDCONT Define", blocks, [1, 1, 2, 2, 3, 3, 4])])
    out = chunk_document(doc, version="1", cfg=CFG)
    assert len(out.parents) > 1
    assert out.subdivided_sections == ("5.4 AT+CGDCONT Define",)
    for n, parent in enumerate(out.parents, start=1):
        assert parent.section.endswith(f"(parte {n}/{len(out.parents)})")
        assert parent.text.startswith("5.4 AT+CGDCONT Define")
        assert parent.token_count <= CFG.parent_target_tokens
    # las páginas de cada parte son las de sus propios bloques, no las de toda la sección
    assert out.parents[0].page_start == 1 and out.parents[-1].page_end == 4
    assert out.parents[0].page_end < out.parents[-1].page_end


def test_child_pages_follow_the_block_they_come_from():
    blocks = ["\n".join(_line(i) for i in range(10)), "\n".join(_line(i) for i in range(10, 20))]
    doc = _doc([_seg(0, "6.1 Titulo", blocks, [5, 5, 8])])
    out = chunk_document(doc, version="1", cfg=CFG)
    assert out.children[0].page_start == 5
    assert out.children[-1].page_end == 8


def test_skips_toc_front_matter_and_title_only_sections():
    doc = _doc([
        _seg(0, "(front matter)", ["portada"], [1, 1], kind="front_matter", level=0),
        _seg(1, "Contents", ["1 Intro ........ 4"], [2, 2], kind="toc"),
        _seg(2, "4 Capitulo", [], [3], path=["4 Capitulo"]),
        _seg(3, "4.1 AT+QPSMS Modo ahorro", ["Describe el modo de ahorro de energia extendido."], [3, 3]),
    ])
    out = chunk_document(doc, version="1", cfg=CFG)
    assert {s.reason for s in out.skipped} == {"front_matter", "toc", "sin_contenido"}
    assert [p.section for p in out.parents] == ["4.1 AT+QPSMS Modo ahorro"]


def test_ids_are_stable_and_change_with_content():
    seg = _seg(0, "7.1 AT+QX Algo", ["Texto del comando con detalle suficiente."], [1, 1])
    a = chunk_document(_doc([seg]), version="1", cfg=CFG)
    b = chunk_document(_doc([seg]), version="1", cfg=CFG)
    assert [p.parent_id for p in a.parents] == [p.parent_id for p in b.parents]
    assert [c.child_id for c in a.children] == [c.child_id for c in b.children]
    changed = _seg(0, "7.1 AT+QX Algo", ["Texto distinto del comando con detalle."], [1, 1])
    assert chunk_document(_doc([changed]), version="1", cfg=CFG).parents[0].parent_id != a.parents[0].parent_id
    assert chunk_document(_doc([seg]), version="2", cfg=CFG).parents[0].parent_id != a.parents[0].parent_id


def test_identifiers_are_literal_and_metadata_is_filled():
    text = "Use AT+QMTOPEN antes de AT+QMTCONN. Luego AT+QMTOPEN otra vez. No inventa AT+."
    assert extract_identifiers(text) == ["AT+QMTOPEN", "AT+QMTCONN"]
    doc = _doc([_seg(0, "3.3.2 AT+QMTOPEN Abre", ["Abre la conexion; luego AT+QMTCONN."], [1, 1])])
    child = chunk_document(doc, version="1.2", cfg=CFG, title="MQTT Application Note").children[0]
    assert child.identifiers == ["AT+QMTOPEN", "AT+QMTCONN"]
    assert child.metadata["document_title"] == "MQTT Application Note"
    assert child.metadata["version"] == "1.2"


def test_store_roundtrip_get_many_order_and_unknown_id(tmp_path):
    doc = _doc([
        _seg(0, "1.1 AT+QA Uno", ["Primer comando documentado aqui."], [1, 1]),
        _seg(1, "1.2 AT+QB Dos", ["Segundo comando documentado aqui."], [2, 2]),
    ])
    out = chunk_document(doc, version="1", cfg=CFG)
    write_chunked(out, tmp_path)
    store = FileChunkStore.from_directory(tmp_path)
    ids = [p.parent_id for p in out.parents]
    assert [p.parent_id for p in store.get_many([ids[1], ids[0], ids[1]])] == [ids[1], ids[0]]
    assert store.get_many([]) == []
    with pytest.raises(UnknownParentError):
        store.get_many(["no-existe"])


def test_empty_directory_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        FileChunkStore.from_directory(tmp_path)
