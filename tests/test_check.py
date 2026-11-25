from langchain_core.messages import AIMessage

from backend.agents import data_check_agent as dca
from backend.agents.data_check_agent import check, detect_outliers, merge_check_results
from backend.state import DataReportState

DEMO = "data/demo_kunden.csv"
SELECT = "Wähle NUR"
JUDGE = "Datenqualitäts-Experte"


def _state(path):
    return DataReportState(raw_data=path)


def test_kategorien_inkonsistent():
    res = dca.checking_inconsistent_categories.invoke({"csv_path": DEMO})
    assert res["quality"] == "low"
    assert any("kundensegment" in i for i in res["issues"])


def test_duplikate():
    res = dca.checking_duplicates.invoke({"csv_path": DEMO})
    assert any("8" in i for i in res["issues"])


def test_saubere_datei_high(fake_llm, tmp_path):
    p = tmp_path / "sauber.csv"
    rows = ["kunden_id;alter;segment"] + [f"{i};{30 + i % 7};Basis" for i in range(20)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    fake_llm([])
    out = check(_state(str(p)))
    assert out["quality"] == "high"
    assert out["issues"] == []
    assert out["quality_result"] is True


def test_fallback_ohne_toolcalls(fake_llm):
    fake_llm([])
    out = check(_state(DEMO))
    assert out["quality"] == "low"
    text = " ".join(out["issues"])
    assert "Fehlende Werte in " in text
    assert "kundensegment" in text
    assert "8 exakte Duplikate" in text


def test_falscher_pfad_wird_ueberschrieben(fake_llm):
    call = AIMessage(
        content="",
        tool_calls=[{"name": "checking_missing_values",
                     "args": {"csv_path": "/gibt/es/nicht.csv"}, "id": "call_1"}],
    )
    fake_llm([("expert Data Analyst", call)])
    out = check(_state(DEMO))
    assert any(i.startswith("Fehlende Werte in ") for i in out["issues"])


def test_outlier_problematisch(fake_llm):
    fake_llm([(SELECT, '["alter"]'), (JUDGE, '["alter"]')])
    res = detect_outliers(DEMO)
    assert res["outlier_columns"] == ["alter"]
    assert res["quality"] == "low"
    assert res["issues"] == ["Unplausible Ausreißer in Spalten: alter"]


def test_outlier_plausibel(fake_llm):
    fake_llm([(SELECT, '["alter"]'), (JUDGE, "[]")])
    res = detect_outliers(DEMO)
    assert res["outlier_columns"] == []
    assert res["quality"] == "high"


def test_merge_check_results():
    res = merge_check_results([
        {"quality_result": False, "quality": "low", "issues": ["a", "b"], "outlier_columns": ["x"]},
        {"quality_result": True, "quality": "high"},
        {"quality_result": False, "quality": "low", "issues": ["b", "c"]},
    ])
    assert res == {"quality": "low", "quality_result": False,
                   "issues": ["a", "b", "c"], "outlier_columns": ["x"]}
