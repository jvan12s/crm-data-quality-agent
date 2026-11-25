from pathlib import Path

from backend import config


def test_graph_kompiliert():
    from backend.main import app

    assert {"Check", "preprocess", "analysis", "report"} <= set(app.get_graph().nodes)


def test_config_defaults(monkeypatch):
    import importlib

    for name in ("OLLAMA_MODEL", "OLLAMA_BASE_URL", "OUTPUT_DIR"):
        monkeypatch.delenv(name, raising=False)
    importlib.reload(config)
    try:
        assert config.OLLAMA_MODEL == "ministral-3:3b"
        assert config.OLLAMA_BASE_URL == "http://localhost:11434"
        assert config.OUTPUT_DIR == Path("output")
    finally:
        importlib.reload(config)
