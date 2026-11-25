from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")


def _click(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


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
    _click(at, "Beispieldaten verwenden")
    _click(at, "Analyse starten")
    assert not at.exception
    assert not at.error
    assert [t.label for t in at.tabs] == ["Report", "Kennzahlen", "Datenqualität & Bereinigung"]
    assert any("Analyse abgeschlossen in" in s.value for s in at.success)


def test_app_ohne_datei_meldet_fehler():
    at = AppTest.from_file(APP, default_timeout=30).run()
    _click(at, "Analyse starten")
    assert "Bitte eine CSV-Datei" in at.error[0].value


def test_beispieldaten_abwaehlen():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert "Beispieldaten abwählen" not in [b.label for b in at.button]
    _click(at, "Beispieldaten verwenden")
    assert "Beispieldaten abwählen" in [b.label for b in at.button]
    _click(at, "Beispieldaten abwählen")
    assert not at.session_state.filtered_state.get("use_demo")
    assert "Beispieldaten abwählen" not in [b.label for b in at.button]
    _click(at, "Analyse starten")
    assert "Bitte eine CSV-Datei" in at.error[0].value


def test_hinweis_bei_geaenderten_eingaben(fake_llm, tmp_output):
    fake_llm([("Datenanalyst", "### Fazit\nAlles im Rahmen.")], default="")
    at = AppTest.from_file(APP, default_timeout=60).run()
    _click(at, "Beispieldaten verwenden")
    _click(at, "Analyse starten")
    hint = "Ergebnis stammt vom letzten Lauf mit anderen Eingaben."
    assert hint not in [c.value for c in at.caption]
    at.text_area[0].set_value("Andere Frage").run()
    assert hint in [c.value for c in at.caption]
    at.text_area[0].set_value("Welche Kundengruppen sollten wir priorisieren, und wo gibt es Auffälligkeiten?").run()
    assert hint not in [c.value for c in at.caption]
    at.text_input[0].set_value("Churn Rate").run()
    assert hint in [c.value for c in at.caption]


def test_fehlerfall_setzt_fehlerstatus(fake_llm, tmp_output):
    fake_llm([], default=ConnectionError("connection refused"))
    at = AppTest.from_file(APP, default_timeout=60).run()
    _click(at, "Beispieldaten verwenden")
    _click(at, "Analyse starten")
    assert not at.exception
    assert any("Ollama ist nicht erreichbar" in e.value for e in at.error)
    assert at.status[0].label == "Analyse fehlgeschlagen"
    assert at.status[0].state == "error"
