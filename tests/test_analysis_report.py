from pathlib import Path

from backend.state import DataReportState

DEMO = str(Path(__file__).resolve().parent.parent / "data" / "demo_kunden.csv")

KPI_RESULTS = {
    "basis": {"zeilen": 100, "spalten": 5},
    "numerisch": {}, "kategorien": {}, "je_kategorie": {}, "aktualitaet": {},
    "kpis": [{"name": "Churn Rate", "wert": 17.83, "einheit": "%", "basis_n": 100, "berechenbar": True,
              "grund": None, "formel": "Mittelwert der Kündigungs-Flags × 100"}],
}


def test_prompt_enthaelt_kpis(fake_llm):
    from backend.agents.data_analysis_agent import analysis

    llm = fake_llm([], default="### Fazit\nChurn bei 17,83 %.")
    state = DataReportState(request="Wer kündigt?", kpi_results=KPI_RESULTS,
                            issues=["Fehlende Werte in 'alter'"], performed_action=["8 exakte Duplikate entfernt"])
    out = analysis(state)
    assert out == {"analysis_text": "### Fazit\nChurn bei 17,83 %."}
    prompt = llm.calls[-1]
    assert "17.83" in prompt
    assert "Kündigungs-Flags" in prompt  # ensure_ascii=False
    assert "Wer kündigt?" in prompt
    assert "8 exakte Duplikate entfernt" in prompt
    assert "Fehlende Werte in 'alter'" in prompt


def test_code_fences_entfernt(fake_llm):
    from backend.agents.data_analysis_agent import analysis

    fake_llm([], default="```markdown\n### Fazit\nText.\n```\n")
    assert analysis(DataReportState(kpi_results=KPI_RESULTS)) == {"analysis_text": "### Fazit\nText."}


def test_report_knoten():
    from backend.agents.data_report_agent import report

    out = report(DataReportState(analysis_text="### Fazit\n55 % sind erfunden, 17,83 % nicht.",
                                 kpi_results=KPI_RESULTS))
    assert out["unverified_numbers"] == ["55 %"]
    assert "## Berechnete Kennzahlen" in out["report"]


def _run_graph(**kwargs):
    from backend.main import app

    final = {}
    for update in app.stream(DataReportState(**kwargs), stream_mode="updates"):
        for values in update.values():
            final.update(values or {})
    return final


def test_graph_end_to_end(fake_llm, tmp_output):
    args = dict(raw_data=DEMO, kpi=["Churn Rate", "ARPU"], request="Wer kündigt?")
    fake_llm([], default="")
    first = _run_graph(**args)  # Churn auf der bereinigten Datei, wie im Graph berechnet
    churn = next(k for k in first["kpi_results"]["kpis"] if k["name"] == "Churn Rate")["wert"]
    churn_text = f"{churn:.2f}".replace(".", ",")
    answer = f"### Überblick\nDie Churn Rate liegt bei {churn_text} %, geschätzt 987654 Kunden wandern ab."
    llm = fake_llm([("Datenanalyst", answer)], default="")

    final = _run_graph(**args)

    assert any("Datenanalyst" in c and str(churn) in c for c in llm.calls)
    report = final["report"]
    assert "| KPI | Wert | Einheit | Basis n | Formel |" in report
    assert f"| Churn Rate | {churn_text} | % |" in report
    assert final["unverified_numbers"] == ["987654"]
    section = report.split("## Nicht verifizierte Angaben", 1)[1]
    assert "987654" in section and churn_text not in section
    assert "987654 ⚠" in report


def test_run_pipeline_main(fake_llm, tmp_output, capsys):
    from scripts.run_pipeline import main

    fake_llm([("Datenanalyst", "### Fazit\nAlles im Rahmen.")], default="")
    main([DEMO, "--kpi", "Churn Rate, ARPU", "--frage", "Wer kündigt?"])
    path = tmp_output / "report.md"
    assert path.exists()
    assert "## Berechnete Kennzahlen" in path.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert "Gesamt:" in out
