"""Abschlussprüfung: Korrekturen I1–I5 und Minors (geschützte Spalten, deutsche Datumsformate,
Zahlenprüfung bei Prozenten, Absturzpfade, Median je Kategorie)."""
import pandas as pd

from backend.agents import data_preprocess_agent as dpa
from backend.agents.kpi_agent import compute_kpis
from backend.helper import read_csv_auto, select_outlier_columns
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
