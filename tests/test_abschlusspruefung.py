"""Abschlussprüfung: Korrekturen I1–I5 und Minors (geschützte Spalten, deutsche Datumsformate,
Zahlenprüfung bei Prozenten, Absturzpfade, Median je Kategorie)."""
import pandas as pd

from backend.agents import data_preprocess_agent as dpa
from backend.agents.kpi_agent import compute_kpis
from backend.helper import read_csv_auto, select_outlier_columns
from backend.report_builder import find_unverified_numbers
from backend.state import DataReportState

SELECT = "Spaltennamen eines DataFrames"
JUDGE = "Datenqualitäts-Experte"


def _low_churn_csv(tmp_path, n=400):
    """4 % Churn (jede 25. Zeile gekündigt): 1-Werte haben |z| > 3 und wären „Ausreißer“.
    Ein fehlender Wert in `segment` sorgt dafür, dass die Bereinigung tatsächlich läuft."""
    p = tmp_path / "lowchurn.csv"
    pd.DataFrame({
        "kunden_id": range(1, n + 1),
        "segment": [None if i == 3 else ("A" if i % 2 else "B") for i in range(n)],
        "umsatz_monat_eur": [50.5 + (i % 7) for i in range(n)],
        "gekuendigt": [1 if i % 25 == 0 else 0 for i in range(n)],
    }).to_csv(p, sep=";", index=False)
    return p


# --- I1: geschützte Spalten nie im Ausreißer-Pfad ---------------------------------------------

def test_i1_gekuendigt_bleibt_unveraendert(fake_llm, tmp_output, tmp_path):
    from backend.main import app

    p = _low_churn_csv(tmp_path)
    fake_llm([
        (SELECT, "```python\n['umsatz_monat_eur', 'gekuendigt']\n```"),
        (JUDGE, '["gekuendigt"]'),
    ])
    result = app.invoke(DataReportState(raw_data=str(p), kpi=["Churn Rate"]))
    assert "gekuendigt" not in result["outlier_columns"]
    assert result["processed_data"]  # Bereinigung lief
    assert not any("gekuendigt" in a for a in result["performed_action"])
    cleaned = read_csv_auto(result["processed_data"])
    assert cleaned["gekuendigt"].tolist() == read_csv_auto(str(p))["gekuendigt"].tolist()
    churn = result["kpi_results"]["kpis"][0]
    assert churn["wert"] == 4.0 and churn["basis_n"] == 400


def test_i1_spaltenwahl_versteht_codefence_und_filtert_geschuetzte(fake_llm, tmp_path):
    df = read_csv_auto(str(_low_churn_csv(tmp_path)))
    llm = fake_llm([], default="Gern:\n```python\n['umsatz_monat_eur', 'gekuendigt', 'kunden_id']\n```")
    assert select_outlier_columns(llm, df) == ["umsatz_monat_eur"]


def test_i1_spaltenwahl_fallback_ohne_geschuetzte(fake_llm, tmp_path):
    df = read_csv_auto(str(_low_churn_csv(tmp_path)))
    llm = fake_llm([], default="keine Liste")
    assert select_outlier_columns(llm, df) == ["umsatz_monat_eur"]


def test_i1_fix_outliers_ueberspringt_geschuetzte(tmp_path):
    p = _low_churn_csv(tmp_path)
    out = dpa.fix_outliers.invoke({"processed_data": str(p), "columns": ["gekuendigt"]})
    assert out["performed_action"] == []
    assert compute_kpis(str(p), ["Churn Rate"])["kpis"][0]["wert"] == 4.0


def test_i1_detect_outliers_filtert_geschuetzte_selbst(fake_llm, tmp_path, monkeypatch):
    from backend.agents import data_check_agent as dca

    llm = fake_llm([(JUDGE, '["gekuendigt"]')])
    monkeypatch.setattr(dca, "select_outlier_columns", lambda model, df: ["gekuendigt", "kunden_id"])
    out = dca.detect_outliers(str(_low_churn_csv(tmp_path)))
    assert out["outlier_columns"] == []
    assert not any(JUDGE in c for c in llm.calls)  # geschützte Spalten gar nicht erst beurteilen


# --- I2: deutsche Datumsformate ---------------------------------------------------------------

DE_DATES = ["01.02.2026", "15.03.2026", "31.10.2026", "05.10.2026", "12.09.2026", "03.04.2025"]


def _german_dates_csv(tmp_path):
    p = tmp_path / "de.csv"
    pd.DataFrame({"kunden_id": range(1, 7), "umsatz_monat_eur": [10, 20, 30, 40, 50, 60],
                  "kunde_seit": ["01.01.2020"] * 6, "letzte_aktivitaet": DE_DATES}).to_csv(p, sep=";", index=False)
    return p


def test_i2_parse_dates_deutsch_iso_und_rest():
    from backend.helper import parse_dates

    de = parse_dates(pd.Series(DE_DATES + [None]))
    assert de.iloc[2] == pd.Timestamp("2026-10-31") and de.iloc[3] == pd.Timestamp("2026-10-05")
    assert de.notna().sum() == 6
    iso = parse_dates(pd.Series(["2026-10-31", "2026-10-05 12:00", None]))
    assert iso.tolist()[:2] == [pd.Timestamp("2026-10-31"), pd.Timestamp("2026-10-05 12:00")]
    rest = parse_dates(pd.Series(["Oct 31 2026", "kein Datum"]))
    assert rest.iloc[0] == pd.Timestamp("2026-10-31") and pd.isna(rest.iloc[1])


def test_i2_stichtag_und_aktive_quote_mit_deutschen_daten(tmp_path):
    res = compute_kpis(str(_german_dates_csv(tmp_path)), ["Aktive-Kunden-Quote", "CLV"])
    assert res["aktualitaet"]["letzte_aktivitaet"]["stichtag"] == "2026-10-31"
    aktiv, clv = res["kpis"]
    # aktiv (≤ 90 Tage vor 31.10.2026): 31.10., 05.10., 12.09. -> 3 von 6
    assert aktiv["wert"] == 50.0 and aktiv["basis_n"] == 6
    months = (pd.Timestamp("2026-10-31") - pd.Timestamp("2020-01-01")).days / 30.4375
    assert clv["wert"] == round(35 * months, 2) and clv["basis_n"] == 6


def test_i2_typerkennung_und_umwandlung_deutscher_daten(tmp_path):
    from backend.agents.data_check_agent import infer_column_types

    p = _german_dates_csv(tmp_path)
    types = infer_column_types(read_csv_auto(str(p)))
    assert types["letzte_aktivitaet"] == "datetime" and types["kunde_seit"] == "datetime"
    dpa.coerce_types(str(p), {"letzte_aktivitaet": "datetime"})
    converted = pd.to_datetime(read_csv_auto(str(p))["letzte_aktivitaet"], format="ISO8601")
    assert converted.iloc[2] == pd.Timestamp("2026-10-31")
    assert converted.iloc[3] == pd.Timestamp("2026-10-05")  # nicht 10. Mai (Tag/Monat vertauscht)


# --- I3: Zahlenprüfung bei Prozenten, Abschneiden, Endnullen ---------------------------------

def _kpi_results(**extra):
    base = {"basis": {"zeilen": 500, "spalten": 10}, "numerisch": {}, "kategorien": {},
            "je_kategorie": {}, "aktualitaet": {}, "kpis": []}
    base.update(extra)
    return base


DEMO = "data/demo_kunden.csv"


def _demo_run(fake_llm):
    """Kompletter Graph-Lauf auf den Demodaten (Fake-LLM beanstandet nur `alter`)."""
    from backend.main import app

    fake_llm([(JUDGE, '["alter"]')])
    return app.invoke(DataReportState(raw_data=DEMO, kpi=["Churn Rate", "ARPU", "CLV", "Aktive-Kunden-Quote"]))


def _check(text, result):
    return find_unverified_numbers(text, result["kpi_results"], result["performed_action"], result["issues"])


def test_i3_prozente_gegen_demo_ergebnisse(fake_llm, tmp_output):
    result = _demo_run(fake_llm)
    werte = {k["name"]: k["wert"] for k in result["kpi_results"]["kpis"]}
    assert werte["Churn Rate"] == 21.05 and werte["Aktive-Kunden-Quote"] == 12.24
    assert _check("Churn 37 %.", result) == ["37 %"]
    assert _check("Nur 5 % kündigen.", result) == ["5 %"]          # (a) kleine Zahl mit % wird geprüft
    assert _check("Rund 90 % sind zufrieden.", result) == ["90 %"]  # (b) Maximalalter 90 belegt keine 90 %
    assert _check("Churn 21 % und aktiv 12 %.", result) == []
    assert _check("Grenze 70 %.", result) == ["70 %"]  # 70 steht nirgends mit %


def test_i3_prozent_nur_gegen_kpis_anteile_und_prozentangaben():
    kr = _kpi_results(numerisch={"alter": {"n": 37, "max": 90.0, "mittelwert": 45.0}},
                      aktualitaet={"a": {"anteil_aktiv_90_tage": 0.9}})
    assert find_unverified_numbers("37 Kunden, 37 %, 45 % und 90 %", kr, []) == ["37 %", "45 %"]
    assert find_unverified_numbers("Schwelle 60 %", kr, [], issues=["mehr als 60% fehlende Werte"]) == []
    assert find_unverified_numbers("Schwelle 60 %", kr, [], issues=["60 Zeilen"]) == ["60 %"]
    assert find_unverified_numbers("Es gibt 3 Segmente.", kr, []) == []  # ohne % weiter ignoriert


def test_i3_abschneiden_ab_1000_und_endnullen_hoechstens_10_prozent():
    def mittel(wert):
        return _kpi_results(numerisch={"einlagen_eur": {"mittelwert": wert}})

    assert find_unverified_numbers("Premium 23.417 €", mittel(23417.51), []) == []
    assert find_unverified_numbers("Wert 30.000 €", mittel(26896.89), []) == ["30.000"]
    assert find_unverified_numbers("Wert 26.900 €", mittel(26896.89), []) == []
    assert find_unverified_numbers("Wert 47", mittel(47.6), []) == ["47"]  # unter 1000: kein Abschneiden


def test_i3_beispielreport_nur_echter_fund(fake_llm, tmp_output):
    from pathlib import Path

    result = _demo_run(fake_llm)
    werte = [k["wert"] for k in result["kpi_results"]["kpis"]]
    assert werte == [21.05, 86.78, 6644.19, 12.24]  # gleiche Zahlen wie im echten Lauf des Beispielreports
    doc = Path("docs/beispielreport.md").read_text(encoding="utf-8")
    summary = doc.split("## Zusammenfassung (KI-generiert)")[1].split("## Berechnete Kennzahlen")[0]
    assert summary.count("⚠") == 1  # genau der echte Fund "80 %"
    assert _check(summary, result) == ["80 %"]


# --- I4: Absturzpfade durch Modellausgaben -----------------------------------------------------

CHECK = "You MUST use the provided tools"


def _tool_call_msg(z):
    from langchain_core.messages import AIMessage

    return AIMessage(content="", tool_calls=[
        {"name": "checking_outliers_semantic", "id": "c1", "args": {"csv_path": "erfunden.csv", "z_threshold": z}},
        {"name": "checking_duplicates", "id": "c2", "args": {"csv_path": "erfunden.csv", "extra": 1}},
    ])


def test_i4_tool_argumente_des_llm_werden_verworfen(fake_llm):
    from backend.agents.data_check_agent import check

    fake_llm([(JUDGE, '["alter"]')])
    base = check(DataReportState(raw_data=DEMO))
    for z in ("hoch", 0.1):  # unlesbar bzw. viel zu niedrige Schwelle: beides wird ignoriert (fest 3)
        fake_llm([(CHECK, _tool_call_msg(z)), (JUDGE, '["alter"]')])
        out = check(DataReportState(raw_data=DEMO))
        assert sorted(out["issues"]) == sorted(base["issues"])  # Reihenfolge folgt den Tool-Aufrufen
        assert out["outlier_columns"] == ["alter"]


def test_i4_output_parser_exception_faellt_zurueck(fake_llm):
    from langchain_core.exceptions import OutputParserException

    from backend.agents.data_check_agent import check
    from backend.helper import safe_invoke, take_llm_warnings

    take_llm_warnings()
    llm = fake_llm([], default=OutputParserException("kaputtes Tool-Call-JSON"))
    assert safe_invoke(llm, "x", context="Test") is None
    assert take_llm_warnings() == ["Das Sprachmodell lieferte bei „Test“ eine fehlerhafte Antwort; "
                                   "stattdessen wurde das regelbasierte Verfahren genutzt."]
    fake_llm([(JUDGE, '["alter"]')])
    base = check(DataReportState(raw_data=DEMO))
    fake_llm([(CHECK, OutputParserException("kaputt")), (JUDGE, '["alter"]')])
    out = check(DataReportState(raw_data=DEMO))
    assert out["issues"] == base["issues"]
    assert any("Werkzeugauswahl" in w for w in out["llm_warnings"])


# --- I5: Median je Kategorie ----------------------------------------------------------------------

def test_i5_je_kategorie_mit_mittelwert_und_median(tmp_path):
    p = tmp_path / "k.csv"
    pd.DataFrame({"segment": ["A", "A", "A", "B", "B"],
                  "einlagen_eur": [100.0, 200.0, 2_500_000.0, 50.0, 70.0]}).to_csv(p, sep=";", index=False)
    per = compute_kpis(str(p), [])["je_kategorie"]["segment"]["einlagen_eur"]
    assert per["A"] == {"mittelwert": 833433.33, "median": 200.0}
    assert per["B"] == {"mittelwert": 60.0, "median": 60.0}


def test_i5_analyse_prompt_nennt_median_fuer_gruppenvergleiche():
    from backend.templates.analyze_template import Analyze_template

    assert ("Für Vergleiche zwischen Gruppen den Median verwenden; Mittelwerte können durch einzelne "
            "Extremwerte verzerrt sein.") in Analyze_template


# --- Minors ----------------------------------------------------------------------------------------

def test_m1_textspalten_auch_mit_neuem_string_typ():
    from backend.helper import find_inconsistent_categories

    with pd.option_context("future.infer_string", True):  # Standard ab pandas 3: Datentyp "str"
        df = pd.DataFrame({"segment": ["Premium", "premium", "Basis"]})
        assert find_inconsistent_categories(df) == {"segment": [["Premium", "premium"]]}


def test_m2_find_bevorzugt_numerische_und_monatsspalten(tmp_path):
    p = tmp_path / "m2.csv"
    pd.DataFrame({
        "churn_grund": ["Preis", "Umzug", "Preis"],
        "gekuendigt": [1, 0, 0],
        "umsatz_kategorie": ["hoch", "niedrig", "hoch"],
        "umsatz_jahr_eur": [1200.0, 600.0, 2400.0],
        "umsatz_monat_eur": [100.0, 50.0, 200.0],
        "laufzeit": [10, 20, 30],
    }).to_csv(p, sep=";", index=False)
    churn, arpu, clv = compute_kpis(str(p), ["Churn Rate", "ARPU", "CLV"])["kpis"]
    assert churn["wert"] == 33.33
    assert arpu["wert"] == 116.67
    assert clv["wert"] == round((100 * 10 + 50 * 20 + 200 * 30) / 3, 2)


def test_m3_streamlit_telemetrie_aus():
    import tomllib
    from pathlib import Path

    config = tomllib.loads(Path(".streamlit/config.toml").read_text(encoding="utf-8"))
    assert config["browser"]["gatherUsageStats"] is False
