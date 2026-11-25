import hashlib
from pathlib import Path

import pandas as pd
from langchain_core.messages import AIMessage

from backend import helper
from backend.agents import data_preprocess_agent as dpa
from backend.agents.data_check_agent import check
from backend.helper import read_csv_auto
from backend.state import DataReportState

DEMO = "data/demo_kunden.csv"


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _demo_state(fake_llm, rules=()):
    fake_llm([])
    checked = check(DataReportState(raw_data=DEMO))
    state = DataReportState(
        raw_data=DEMO,
        issues=checked["issues"],
        outlier_columns=["alter"],
        inferred_types=checked["inferred_types"],
    )
    fake_llm(list(rules))
    return state


def _calls(*names):
    return AIMessage(
        content="",
        tool_calls=[{"name": n, "args": {"processed_data": "/boese/pfad.csv"}, "id": f"call_{i}"}
                    for i, n in enumerate(names)],
    )


def test_rohdatei_unveraendert(fake_llm, tmp_output):
    before = _hash(DEMO)
    dpa.fix(_demo_state(fake_llm))
    assert _hash(DEMO) == before


def test_ergebnis_demo(fake_llm, tmp_output):
    out = dpa.fix(_demo_state(fake_llm))
    assert Path(out["processed_data"]) == tmp_output / "demo_kunden_bereinigt.csv"
    df = read_csv_auto(out["processed_data"])
    assert len(df) == 500
    assert set(df["kundensegment"]) <= {"Basis", "Standard", "Premium"}
    assert (df["alter"] == 230).sum() == 0
    assert df["einlagen_eur"].isna().sum() == 0
    assert df["gekuendigt"].isna().sum() == 6
    assert df["letzte_aktivitaet"].isna().sum() == 10
    assert (df["einlagen_eur"] == 2500000).sum() == 3
    assert out["df_profile"]


def test_fix_outliers_loescht_keine_zeilen(tmp_path):
    p = tmp_path / "x.csv"
    vals = [30 + i % 5 for i in range(40)] + [230]
    pd.DataFrame({"alter": vals, "nr": range(41)}).to_csv(p, index=False, sep=";")
    res = dpa.fix_outliers.invoke({"processed_data": str(p), "columns": ["alter"]})
    df = read_csv_auto(str(p))
    assert len(df) == 41
    assert df["alter"].isna().sum() == 1
    assert df["alter"].max() < 100
    assert any("1 unplausible Werte in 'alter' als fehlend markiert" in a for a in res["performed_action"])


def test_geschuetzte_spalte_fast_leer(tmp_path):
    p = tmp_path / "x.csv"
    df = pd.DataFrame({"a": range(10), "gekuendigt": [1, 0] + [None] * 8})
    df.to_csv(p, index=False, sep=";")
    res = dpa.fix_missing_values.invoke({"processed_data": str(p), "col_threshold": 0.7})
    out = read_csv_auto(str(p))
    assert "gekuendigt" in out.columns
    assert out["gekuendigt"].isna().sum() == 8
    assert any("8 fehlende Werte in 'gekuendigt' bewusst nicht ersetzt (geschützte Spalte)" in a
               for a in res["performed_action"])


def test_coerce_types_mapping(tmp_path):
    p = tmp_path / "x.csv"
    pd.DataFrame({"alter": ["30", "41", None], "letzte_aktivitaet": ["2025-01-02", "2025-02-03", None]}
                 ).to_csv(p, index=False, sep=";")
    log = dpa.coerce_types(str(p), {"alter": "Int64", "letzte_aktivitaet": "datetime"})
    assert isinstance(log, list) and log
    df = pd.read_csv(p, sep=";", parse_dates=["letzte_aktivitaet"])
    assert str(df["letzte_aktivitaet"].dtype) == "datetime64[ns]"
    assert df["alter"].tolist()[:2] == [30, 41]
    assert "." not in Path(p).read_text().split("\n")[1]


def test_coerce_types_verliert_keine_werte(tmp_path):
    p = tmp_path / "x.csv"
    pd.DataFrame({"name": ["a", "b"], "nr": [1, 2]}).to_csv(p, index=False, sep=";")
    log = dpa.coerce_types(str(p), {"name": "float64"})
    assert read_csv_auto(str(p))["name"].tolist() == ["a", "b"]
    assert any("übersprungen" in line for line in log)


def test_protokoll(fake_llm, tmp_output):
    out = dpa.fix(_demo_state(fake_llm))
    text = "\n".join(out["performed_action"])
    assert "8 exakte Duplikate entfernt" in text
    assert "Schreibweisen in 'kundensegment' vereinheitlicht: 'premium' → 'Premium'" in text
    assert "'Basis ' → 'Basis'" in text
    assert "unplausible Werte in 'alter' als fehlend markiert" in text
    assert "fehlende Werte in 'einlagen_eur'" in text
    assert "bewusst nicht ersetzt (geschützte Spalte)" in text


def test_reihenfolge(fake_llm, tmp_output):
    state = _demo_state(fake_llm, rules=[("fix", _calls("fix_missing_values", "fix_outliers", "erfundenes_tool"))])
    out = dpa.fix(state)
    df = read_csv_auto(out["processed_data"])
    assert df["alter"].isna().sum() == 0
    assert (df["alter"] == 230).sum() == 0
    actions = out["performed_action"]
    i_out = next(i for i, a in enumerate(actions) if "unplausible" in a)
    i_mis = next(i for i, a in enumerate(actions) if "'alter'" in a and "ersetzt" in a)
    assert i_out < i_mis


def test_state_nicht_mutiert(fake_llm, tmp_output):
    state = _demo_state(fake_llm)
    dpa.fix(state)
    assert state.processed_data is None
    assert state.performed_action == []


def test_cp1252_ende_zu_ende(fake_llm, tmp_output, tmp_path):
    p = tmp_path / "kunden.csv"
    p.write_bytes("id;name;ort\n1;Müller;Köln\n2;Müller;Köln\n3;Schäfer;Köln\n".encode("cp1252"))
    fake_llm([])
    out = dpa.fix(DataReportState(raw_data=str(p), issues=["x"]))
    df = read_csv_auto(out["processed_data"])
    assert len(df) == 3
    assert "Müller" in set(df["name"])


def test_is_protected_column():
    s = pd.Series([1, 2])
    for n in ["id", "kunden_id", "customer_id", "gekuendigt", "Churn", "target", "kunde_seit",
              "letzte_aktivitaet", "transaction_date"]:
        assert helper.is_protected_column(n, s), n
    for n in ["alter", "einlagen_eur", "kundensegment"]:
        assert not helper.is_protected_column(n, s), n
    assert helper.is_protected_column("x", pd.Series(pd.to_datetime(["2025-01-01"])))
