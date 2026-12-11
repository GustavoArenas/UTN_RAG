import pytest

from jarvis.settings import ConfigError, get_secret, load_settings


def test_default_config_loads_and_is_pre_delivery():
    s = load_settings()
    assert s.phase == "pre_delivery"
    assert s.embedding.dimensions == 768
    assert s.features.operational_sql is False
    assert s.features.autonomous_agent is False


def test_pre_delivery_rejects_operational_sql(tmp_path):
    cfg = tmp_path / "rag.yaml"
    text = open("config/rag.yaml", encoding="utf-8").read().replace(
        "operational_sql: false", "operational_sql: true"
    )
    cfg.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(cfg)


def test_overlap_must_be_smaller_than_child(tmp_path):
    cfg = tmp_path / "rag.yaml"
    text = open("config/rag.yaml", encoding="utf-8").read().replace(
        "child_overlap_tokens: 60", "child_overlap_tokens: 400"
    )
    cfg.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings(cfg)


def test_missing_config_file_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_settings(tmp_path / "no_existe.yaml")


def test_missing_secret_raises(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ConfigError):
        get_secret("GEMINI_API_KEY")
