"""Task 6c: gebündeltes Ausreißer-Urteil mit Werten, kürzerer KI-Text, pandas-Typerkennung, deutsche Texte."""
import pandas as pd

from backend import config
from backend.agents import data_check_agent as dca
from backend.agents import data_preprocess_agent as dpa
from backend.agents.data_analysis_agent import analysis
from backend.agents.data_check_agent import check, detect_outliers, infer_column_types
from backend.helper import llm_judge_outliers, read_csv_auto, take_llm_warnings
from backend.state import DataReportState

DEMO = "data/demo_kunden.csv"
SELECT = "Wähle NUR"
JUDGE = "Datenqualitäts-Experte"
TYPEN = "Zieltyp"

CAND = {
    "alter": {"anzahl": 500, "median": 45.0, "p05": 22.0, "p95": 71.0, "min": 18, "max": 230,
              "auffaellige_werte": [230, 230]},
    "einlagen_eur": {"anzahl": 480, "median": 4100.5, "p05": 100.0, "p95": 52000.0, "min": 0.0,
                     "max": 2500000, "auffaellige_werte": [2500000, 2500000, 2500000]},
}


# --- A: gebündeltes Ausreißer-Urteil ---------------------------------------------------------

def test_judge_prompt_enthaelt_werte(fake_llm):
    llm = fake_llm([], default="[]")
    llm_judge_outliers(llm, CAND)
    prompt = llm.calls[0]
    assert "230" in prompt and "2500000" in prompt
    assert "alter" in prompt and "einlagen_eur" in prompt
    assert "Im Zweifel" in prompt


def test_judge_gibt_nur_problematische_spalten(fake_llm):
    llm = fake_llm([], default='["alter"]')
    assert llm_judge_outliers(llm, CAND) == ["alter"]


def test_judge_ignoriert_unbekannte_spalten(fake_llm):
    llm = fake_llm([], default='["alter", "erfunden", "einlagen_eur"]')
    assert llm_judge_outliers(llm, CAND) == ["alter", "einlagen_eur"]


def test_judge_unlesbar_ist_leer_mit_warnung(fake_llm):
    take_llm_warnings()
    llm = fake_llm([], default="keine Ahnung")
    assert llm_judge_outliers(llm, CAND) == []
    assert take_llm_warnings()


def test_judge_codefence_und_set_literal(fake_llm):
    llm = fake_llm([], default='```json\n["alter"]\n```')
    assert llm_judge_outliers(llm, CAND) == ["alter"]


def test_judge_ohne_kandidaten_kein_aufruf(fake_llm):
    llm = fake_llm([])
    assert llm_judge_outliers(llm, {}) == []
    assert llm.calls == []


def test_ein_aufruf_bei_drei_spalten(fake_llm, tmp_path):
    rows = ["a;b;c"] + [f"{i % 5 + 1};{i % 4 + 1};{i % 3 + 1}" for i in range(40)]
    rows.append("9000;8000;7000")
    p = tmp_path / "x.csv"
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    llm = fake_llm([(SELECT, '["a", "b", "c"]'), (JUDGE, '["b"]')])
    res = detect_outliers(str(p))
    assert res["outlier_columns"] == ["b"]
    assert sum(JUDGE in c for c in llm.calls) == 1
    judge_prompt = next(c for c in llm.calls if JUDGE in c)
    assert "9000" in judge_prompt and "8000" in judge_prompt and "7000" in judge_prompt


def test_detect_outliers_prompt_mit_demo_werten(fake_llm):
    llm = fake_llm([(SELECT, '["alter", "einlagen_eur"]'), (JUDGE, '["alter"]')])
    res = detect_outliers(DEMO)
    assert res["outlier_columns"] == ["alter"]
    assert res["issues"] == ["Unplausible Ausreißer in Spalten: alter"]
    prompt = next(c for c in llm.calls if JUDGE in c)
    assert "230" in prompt and "2500000" in prompt


# --- B: kürzerer KI-Text ------------------------------------------------------------------------

def test_analyse_prompt_150_woerter(fake_llm):
    llm = fake_llm([], default="### Titel\nText")
    analysis(DataReportState(kpi_results={"kpis": []}))
    assert "150 Wörter" in llm.calls[0]


def test_analyse_begrenzt_antwortlaenge(monkeypatch):
    from backend.agents import data_analysis_agent as daa

    captured = {}

    class Bound:
        def invoke(self, messages):
            from langchain_core.messages import AIMessage
            return AIMessage(content="### Titel")

    class Model:
        def bind(self, **kwargs):
            captured.update(kwargs)
            return Bound()

    monkeypatch.setattr(daa, "model", Model())
    monkeypatch.setattr(config, "OLLAMA_NUM_PREDICT_ANALYSE", 123)
    analysis(DataReportState(kpi_results={"kpis": []}))
    assert captured["options"]["num_predict"] == 123
    assert captured["options"]["temperature"] == 0.0


def test_config_default_num_predict():
    assert isinstance(config.OLLAMA_NUM_PREDICT_ANALYSE, int)


# --- C: Typerkennung per pandas ---------------------------------------------------------------

def test_infer_column_types_demo():
    types = infer_column_types(read_csv_auto(DEMO))
    assert {c: types[c] for c in ["kunden_id", "alter", "anzahl_produkte", "gekuendigt"]} == {
        "kunden_id": "Int64", "alter": "Int64", "anzahl_produkte": "Int64", "gekuendigt": "Int64"}
    assert types["einlagen_eur"] == "float64" and types["umsatz_monat_eur"] == "float64"
    assert types["kunde_seit"] == "datetime" and types["letzte_aktivitaet"] == "datetime"
    assert types["kundensegment"] == "string" and types["bundesland"] == "string"


def test_infer_column_types_datum_schwelle():
    ok = ["2025-01-01"] * 19 + ["kaputt"]
    bad = ["2025-01-01"] * 18 + ["kaputt", "x"]
    df = pd.DataFrame({"ok": ok, "bad": bad, "leer": [None] * 20, "bool": [True, False] * 10})
    t = infer_column_types(df)
    assert t["ok"] == "datetime" and t["bad"] == "string" and t["leer"] == "string"
    assert t["bool"] == "Int64"


def test_check_pandas_ruft_llm_typerkennung_nicht(fake_llm, monkeypatch):
    monkeypatch.setattr(config, "TYPE_INFERENCE", "pandas")
    llm = fake_llm([])
    out = check(DataReportState(raw_data=DEMO))
    assert not any(TYPEN in c for c in llm.calls)
    assert out["inferred_types"]["alter"] == "Int64"


def test_check_llm_ruft_llm_typerkennung(fake_llm, monkeypatch):
    monkeypatch.setattr(config, "TYPE_INFERENCE", "llm")
    llm = fake_llm([(TYPEN, '{"alter": "Int64"}')])
    out = check(DataReportState(raw_data=DEMO))
    assert any(TYPEN in c for c in llm.calls)
    assert out["inferred_types"] == {"alter": "Int64"}


# --- D: deutsche Texte, entrauschtes Protokoll -----------------------------------------------

def test_fehlende_werte_text():
    res = dca.checking_missing_values.invoke({"csv_path": DEMO})
    (issue,) = res["issues"]
    df = read_csv_auto(DEMO)
    miss = df.isna().sum()
    miss = miss[miss > 0]
    expected = (f"Fehlende Werte in {len(miss)} Spalten: "
                + ", ".join(f"{c} ({int(n)})" for c, n in miss.items()))
    assert issue == expected
    assert issue.startswith("Fehlende Werte in ") and "einlagen_eur (" in issue


def test_coerce_types_protokolliert_nur_aenderungen(tmp_path):
    p = tmp_path / "x.csv"
    pd.DataFrame({"a": [1, 2, 3], "b": [1.5, 2.5, 3.5], "c": ["x", "y", "z"],
                  "d": [1.0, 2.0, None], "e": ["2025-01-02", "2025-02-03", None]}
                 ).to_csv(p, index=False, sep=";")
    log = dpa.coerce_types(str(p), {"a": "Int64", "b": "float64", "c": "string",
                                    "d": "Int64", "e": "datetime"})
    assert log == ["Spalte 'd' in Typ Int64 umgewandelt", "Spalte 'e' in Typ datetime umgewandelt"]


def test_fix_missing_values_issues_deutsch(tmp_path):
    p = tmp_path / "m.csv"
    pd.DataFrame({"a": [1, None, 3], "t": ["x", None, "x"], "z": [None, None, None]}
                 ).to_csv(p, index=False, sep=";")
    res = dpa.fix_missing_values.invoke({"processed_data": str(p)})
    text = " ".join(res["issues"])
    assert "Dropped" not in text and "Imputed" not in text and "Missing" not in text
    assert "fehlenden Werten entfernt: z" in text
