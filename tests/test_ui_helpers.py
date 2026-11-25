import httpx
import ollama

from backend import config
from frontend import ui_helpers as ui


def test_parse_kpis():
    assert ui.parse_kpis(" Churn Rate, ,ARPU ") == ["Churn Rate", "ARPU"]


def test_safe_upload_path_traversal(tmp_path):
    p = ui.safe_upload_path(tmp_path, "../../etc/passwd.csv")
    assert p.name == "passwd.csv"
    assert p.parent == tmp_path / "uploads"
    assert p.parent.is_dir()


def test_safe_upload_path_sonderzeichen(tmp_path):
    p = ui.safe_upload_path(tmp_path, "Kunden Export (1)ä.csv")
    assert p.name == "Kunden_Export__1__.csv"
    assert p.parent == tmp_path / "uploads"


def test_kpi_table_nur_berechenbare():
    res = {"kpis": [
        {"name": "ARPU", "wert": 12.5, "einheit": "EUR", "basis_n": 10, "berechenbar": True, "formel": "a/b"},
        {"name": "CLV", "wert": None, "berechenbar": False, "grund": "x"},
    ]}
    df = ui.kpi_table(res)
    assert list(df.columns) == ["KPI", "Wert", "Einheit", "Basis n", "Formel"]
    assert df["KPI"].tolist() == ["ARPU"]
    assert list(ui.kpi_table({}).columns) == ["KPI", "Wert", "Einheit", "Basis n", "Formel"]


def test_friendly_error_ollama_aus():
    for exc in (ConnectionError("Connection refused"), httpx.ConnectError("boom"),
                RuntimeError("[Errno 61] Connection refused")):
        msg = ui.friendly_error(exc)
        assert "Ollama ist nicht erreichbar" in msg
        assert f"ollama pull {config.OLLAMA_MODEL}" in msg


def test_friendly_error_modell_fehlt():
    msg = ui.friendly_error(ollama.ResponseError("model 'x' not found", 404))
    assert "nicht installiert" in msg and config.OLLAMA_MODEL in msg
    assert "nicht installiert" in ui.friendly_error(ollama.ResponseError("anything", 404))


def test_friendly_error_generisch():
    msg = ui.friendly_error(ValueError("kaputt"))
    assert "ValueError" in msg


def test_initial_state():
    s = ui.build_initial_state("a.csv", "Frage?", ["ARPU"])
    assert (s.raw_data, s.request, s.kpi) == ("a.csv", "Frage?", ["ARPU"])


def test_node_labels_geteilt():
    from backend.node_labels import NODE_LABELS
    assert ui.NODE_LABELS is NODE_LABELS
    assert ui.NODE_LABELS["analysis"] == "Ergebnisse formulieren (LLM)"
