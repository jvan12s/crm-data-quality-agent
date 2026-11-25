"""Task 6b: fehlerhafte LLM-Antworten fallen auf das regelbasierte Verhalten zurück."""
import httpx
import pytest
from ollama import ResponseError

from backend.agents import data_preprocess_agent as dpa
from backend.agents.data_analysis_agent import AI_UNAVAILABLE_NOTE, analysis
from backend.agents.data_check_agent import check
from backend.helper import read_csv_auto
from backend.state import DataReportState

DEMO = "data/demo_kunden.csv"
BAD = ResponseError("invalid character ',' after object key", -1)


def _baseline_issues(fake_llm):
    fake_llm([])
    return check(DataReportState(raw_data=DEMO))


def test_check_mit_fehlerhafter_antwort(fake_llm):
    base = _baseline_issues(fake_llm)
    fake_llm([], default=BAD)
    out = check(DataReportState(raw_data=DEMO))
    assert out["quality"] == "low"
    assert out["issues"] == base["issues"]
    assert out["llm_warnings"]
    assert any("Werkzeugauswahl" in w for w in out["llm_warnings"])


def test_fix_mit_fehlerhafter_antwort(fake_llm, tmp_output):
    base = _baseline_issues(fake_llm)
    state = DataReportState(raw_data=DEMO, issues=base["issues"], outlier_columns=["alter"],
                            inferred_types=base["inferred_types"])
    fake_llm([], default=BAD)
    out = dpa.fix(state)
    assert len(read_csv_auto(out["processed_data"])) == 500
    assert any(a.startswith("Hinweis: Das Sprachmodell lieferte bei der Werkzeugauswahl") for a in out["performed_action"])
    assert out["llm_warnings"]


def test_analysis_mit_fehlerhafter_antwort(fake_llm):
    fake_llm([], default=BAD)
    out = analysis(DataReportState(kpi_results={"kpis": []}))
    assert out["analysis_text"] == AI_UNAVAILABLE_NOTE
    assert out["llm_warnings"]


def test_report_mit_hinweisen_und_ki_notiz():
    from backend.agents.data_report_agent import report

    kpi = {"basis": {"zeilen": 3, "spalten": 1},
           "kpis": [{"name": "Churn Rate", "wert": 5.0, "einheit": "%", "basis_n": 3, "berechenbar": True,
                     "grund": None, "formel": "x"}]}
    text = report(DataReportState(analysis_text=AI_UNAVAILABLE_NOTE, kpi_results=kpi,
                                  llm_warnings=["Hinweis A"]))["report"]
    assert "## Berechnete Kennzahlen" in text
    assert "KI-Zusammenfassung nicht verfügbar" in text
    assert "## Hinweise zur KI-Verarbeitung" in text and "- Hinweis A" in text
    assert "## Hinweise zur KI-Verarbeitung" not in report(DataReportState(kpi_results=kpi))["report"]


def test_gesamter_graph_mit_nur_fehlern(fake_llm, tmp_output):
    from backend.main import app

    fake_llm([], default=BAD)
    result = app.invoke(DataReportState(raw_data=DEMO))
    report_text = result["report"]
    assert "## Berechnete Kennzahlen" in report_text
    assert "KI-Zusammenfassung nicht verfügbar" in report_text
    assert "## Hinweise zur KI-Verarbeitung" in report_text
    assert "## Nicht verifizierte Angaben" not in report_text  # Notiz enthält keine Zahlen


@pytest.mark.parametrize("error", [
    httpx.ConnectError("x"),
    ConnectionError("x"),
    ResponseError("model 'x' not found", 404),
])
def test_verbindungsfehler_und_fehlendes_modell_propagieren(fake_llm, tmp_output, error):
    base = _baseline_issues(fake_llm)
    state = DataReportState(raw_data=DEMO, issues=base["issues"], outlier_columns=["alter"],
                            inferred_types=base["inferred_types"])
    fake_llm([], default=error)
    with pytest.raises(type(error)):
        dpa.fix(state)


def test_hinweise_stehen_vor_nicht_verifizierten_angaben():
    from backend.report_builder import build_report

    text, unverified = build_report("Es gibt 4711 Fälle.", {}, [], [], llm_warnings=["Hinweis A"])
    assert unverified
    assert text.index("## Hinweise zur KI-Verarbeitung") < text.index("## Nicht verifizierte Angaben")
