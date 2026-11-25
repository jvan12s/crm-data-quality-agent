from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")


def test_app_rendert():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "CRM Data Quality Agent"
    assert at.text_area[0].value.startswith("Welche Kundengruppen")
    assert at.text_input[0].value == "Churn Rate, ARPU, CLV, Aktive-Kunden-Quote"


def test_app_lauf_mit_fake_llm(fake_llm, tmp_output):
    """Durchlauf mit Fake-LLM (kein Ollama): Beispieldaten -> Start -> Ergebnis-Tabs."""
    fake_llm([("Datenanalyst", "### Fazit\nAlles im Rahmen.")], default="")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.button[0].click().run()  # Beispieldaten verwenden
    at.button[1].click().run()  # Analyse starten
    assert not at.exception
    assert not at.error
    assert [t.label for t in at.tabs] == ["Report", "Kennzahlen", "Datenqualität & Bereinigung"]
    assert any("Analyse abgeschlossen in" in s.value for s in at.success)


def test_app_ohne_datei_meldet_fehler():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[1].click().run()
    assert "Bitte eine CSV-Datei" in at.error[0].value
