import json
from pathlib import Path

import pandas as pd

from backend.agents.kpi_agent import compute_kpis, kpi
from backend.helper import read_csv_auto
from backend.kpi_catalog import KPI_CATALOG, match_kpi
from backend.state import DataReportState

DEMO = str(Path(__file__).resolve().parent.parent / "data" / "demo_kunden.csv")


def _dedup_demo(tmp_path):
    df = read_csv_auto(DEMO).drop_duplicates()
    p = tmp_path / "demo_dedup.csv"
    df.to_csv(p, sep=";", index=False)
    return str(p), df


def _by_name(result):
    return {k["name"]: k for k in result["kpis"]}


def test_churn_rate_demo(tmp_path):
    path, df = _dedup_demo(tmp_path)
    flags = df["gekuendigt"].dropna()
    res = _by_name(compute_kpis(path, ["Churn Rate"]))["Churn Rate"]
    assert res["berechenbar"] is True
    assert res["wert"] == round(flags.mean() * 100, 2)
    assert res["basis_n"] == len(flags)
    assert res["einheit"] == "%"


def test_arpu_und_clv(tmp_path):
    p = tmp_path / "k.csv"
    pd.DataFrame({
        "umsatz_monat_eur": [10.0, 20.0, 30.0],
        "kunde_seit": ["2024-01-01", "2024-07-01", "2025-01-01"],
        "letzte_aktivitaet": ["2025-01-01", "2025-01-01", "2025-01-01"],
    }).to_csv(p, sep=";", index=False)
    k = _by_name(compute_kpis(str(p), []))
    assert k["ARPU"]["wert"] == 20.0
    stichtag = pd.Timestamp("2025-01-01")
    expected = sum(u * (stichtag - pd.Timestamp(s)).days / 30.4375
                   for u, s in [(10, "2024-01-01"), (20, "2024-07-01"), (30, "2025-01-01")]) / 3
    assert k["CLV"]["wert"] == round(expected, 2)
    assert k["CLV"]["basis_n"] == 3
    assert "30.4375" in k["CLV"]["formel"]


def test_aktive_quote_stichtag(tmp_path):
    p = tmp_path / "a.csv"
    pd.DataFrame({"kunden_id": [1, 2, 3, 4],
                  "letzte_aktivitaet": ["2025-06-30", "2025-04-01", "2025-01-01", None]}).to_csv(
        p, sep=";", index=False)
    res = compute_kpis(str(p), ["aktive kunden"])
    a = res["aktualitaet"]["letzte_aktivitaet"]
    assert a["stichtag"] == "2025-06-30"
    # 0 Tage und 90 Tage (Apr 1 -> Jun 30) aktiv, 180 Tage nicht
    assert a["anteil_aktiv_90_tage"] == round(2 / 3, 4)
    k = res["kpis"][0]
    assert k["wert"] == round(2 / 3 * 100, 2)
    assert k["basis_n"] == 3


def test_ohne_churn_spalte(tmp_path):
    path, df = _dedup_demo(tmp_path)
    p = tmp_path / "ohne.csv"
    df.drop(columns=["gekuendigt"]).to_csv(p, sep=";", index=False)
    res = _by_name(compute_kpis(str(p), ["Churn Rate"]))["Churn Rate"]
    assert res["berechenbar"] is False
    assert res["wert"] is None
    assert res["grund"] and "keine passende Spalte gefunden" in res["grund"]


def test_unbekannter_kpi(tmp_path):
    path, _ = _dedup_demo(tmp_path)
    res = compute_kpis(path, ["Net Promoter Score"])["kpis"][0]
    assert res["berechenbar"] is False
    assert res["grund"] == "KPI nicht im Katalog – nicht automatisch berechenbar"


def test_alias_matching():
    assert match_kpi("Customer Churn Rate").name == "Churn Rate"
    assert match_kpi("Kündigungsquote").name == "Churn Rate"
    assert match_kpi("  ARPU ").name == "ARPU"
    assert match_kpi("xyz") is None
    assert len(KPI_CATALOG) == 6


def test_kategorien_limit(tmp_path):
    p = tmp_path / "c.csv"
    pd.DataFrame({
        "viele": [f"v{i}" for i in range(20)],
        "wenige": ["a", "b"] * 10,
        "wert": range(20),
    }).to_csv(p, sep=";", index=False)
    res = compute_kpis(str(p), [])
    assert "viele" not in res["kategorien"]
    assert res["kategorien"]["wenige"] == {"a": 10, "b": 10}
    assert res["je_kategorie"]["wenige"]["wert"] == {"a": {"mittelwert": 9.0, "median": 9.0},
                                                    "b": {"mittelwert": 10.0, "median": 10.0}}


def test_mini_csv(tmp_path):
    p = tmp_path / "m.csv"
    pd.DataFrame({"name": ["x"], "ort": ["y"]}).to_csv(p, sep=";", index=False)
    res = compute_kpis(str(p), [])
    assert res["basis"] == {"zeilen": 1, "spalten": 2}
    assert res["numerisch"] == {}
    assert len(res["kpis"]) == len(KPI_CATALOG)
    assert all(k["berechenbar"] is False and k["wert"] is None for k in res["kpis"])


def test_demo_struktur_json(tmp_path):
    path, _ = _dedup_demo(tmp_path)
    res = compute_kpis(path, [])
    json.dumps(res, allow_nan=False)  # keine numpy-Typen, kein NaN
    assert "kunden_id" not in res["numerisch"]
    assert "gekuendigt" not in res["numerisch"]
    assert set(res["numerisch"]["alter"]) == {"n", "mittelwert", "median", "min", "max"}
    assert all(k["berechenbar"] for k in res["kpis"])


def test_flag_als_strings_und_fremdwerte(tmp_path):
    p = tmp_path / "f.csv"
    pd.DataFrame({"kunden_id": [1, 2, 3, 4, 5], "churn": ["0", "1", "1", "2", None]}).to_csv(p, sep=";", index=False)
    res = compute_kpis(str(p), ["churn rate"])["kpis"][0]
    assert res["basis_n"] == 3
    assert res["wert"] == round(2 / 3 * 100, 2)


def test_kpi_knoten_mutiert_state_nicht(tmp_path):
    path, _ = _dedup_demo(tmp_path)
    state = DataReportState(raw_data=path, kpi=["ARPU"])
    before = state.model_dump()
    out = kpi(state)
    assert set(out) == {"kpi_results"}
    assert out["kpi_results"]["kpis"][0]["name"] == "ARPU"
    assert state.model_dump() == before


def _csv(tmp_path, data, name="x.csv"):
    p = tmp_path / name
    pd.DataFrame(data).to_csv(p, sep=";", index=False)
    return str(p)


def test_einspaltige_csv(tmp_path):
    p = _csv(tmp_path, {"a": [1.5]})
    assert read_csv_auto(p)["a"].tolist() == [1.5]
    res = compute_kpis(p, [])
    assert res["basis"] == {"zeilen": 1, "spalten": 1}
    assert all(k["berechenbar"] is False and k["wert"] is None for k in res["kpis"])


def test_clv_numerische_laufzeit(tmp_path):
    p = _csv(tmp_path, {"umsatz": [1, 2], "tenure": [12, 24]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]
    assert k["berechenbar"] is True
    assert k["wert"] == 30.0
    assert "Monate" in k["formel"] and "numerisch" in k["formel"]


def test_clv_unlesbare_startspalte(tmp_path):
    p = _csv(tmp_path, {"umsatz": [1, 2], "vertragsbeginn": ["bald", "nie"]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]
    assert k["berechenbar"] is False and k["wert"] is None and k["grund"]


def test_clv_beginn_nach_stichtag_wird_uebersprungen(tmp_path):
    p = _csv(tmp_path, {"umsatz_monat": [10, 10],
                        "kunde_seit": ["2024-01-01", "2025-06-01"],
                        "letzte_aktivitaet": ["2025-01-01", "2025-01-01"]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]
    assert k["basis_n"] == 1
    assert k["wert"] == round(10 * (pd.Timestamp("2025-01-01") - pd.Timestamp("2024-01-01")).days / 30.4375, 2)


def test_clv_stichtag_fallback_startspalte(tmp_path):
    p = _csv(tmp_path, {"umsatz_monat": [10, 10], "kunde_seit": ["2024-01-01", "2025-01-01"]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]
    # Stichtag = 2025-01-01: nur erste Zeile hat > 0 Monate, zweite 0
    days = (pd.Timestamp("2025-01-01") - pd.Timestamp("2024-01-01")).days
    assert k["wert"] == round(10 * days / 30.4375 / 2, 2)
    assert k["basis_n"] == 2


def test_match_kpi_grenzen():
    assert match_kpi("age").name == "Durchschnittsalter"
    assert match_kpi("average age").name == "Durchschnittsalter"
    assert match_kpi("user") is None
    assert match_kpi("kunde") is None
    assert match_kpi("revenue per user").name == "ARPU"
    assert match_kpi("wie hoch ist die churn rate?").name == "Churn Rate"
    assert match_kpi("Customer Churn Rate").name == "Churn Rate"
    assert match_kpi("quote") is None


def test_clv_yyyymmdd_ganzzahl_ist_datum(tmp_path):
    p = _csv(tmp_path, {"umsatz_monat": [10, 10], "kunde_seit": [20240101, 20230101],
                        "letzte_aktivitaet": ["2025-01-01", "2025-01-01"]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]
    s = pd.Timestamp("2025-01-01")
    exp = sum(10 * (s - pd.Timestamp(x)).days / 30.4375 for x in ("2024-01-01", "2023-01-01")) / 2
    assert k["wert"] == round(exp, 2) and k["wert"] < 1000


def test_match_kpi_satzzeichen():
    assert match_kpi("Was ist der ARPU?").name == "ARPU"
    assert match_kpi("kündigungsquote?").name == "Churn Rate"


def test_clv_nicht_ganzzahlige_werte_im_datumsbereich(tmp_path):
    p = _csv(tmp_path, {"umsatz_monat": [10, 10], "kunde_seit": [20240101.5, 20230101.0]})
    k = _by_name(compute_kpis(p, ["CLV"]))["CLV"]  # kein Absturz; als Monate gelesen
    assert k["berechenbar"] is True
