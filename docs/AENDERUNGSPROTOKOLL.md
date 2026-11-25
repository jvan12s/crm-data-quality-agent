# Änderungsprotokoll

Ausgangspunkt ist Commit `fdaa701` mit Jans Originalcode. Jede Änderung danach ist hier begründet, jeweils mit Was / Vorher / Problem / Nachher / Warum.

## Task 1 – Projektgerüst, Konfiguration, Test-Infrastruktur, CI

### `__init__.py` umbenannt
- **Was:** `backend/ __init__.py` und `backend/agents/ __init__.py` heißen jetzt `__init__.py`.
- **Vorher:** Die Dateinamen hatten ein führendes Leerzeichen.
- **Problem:** Python erkennt nur exakt `__init__.py` als Paketdatei; mit Leerzeichen ist der Ordner kein reguläres Paket.
- **Nachher:** Korrekte Dateinamen, zusätzlich leere `__init__.py` in `backend/models` und `backend/templates`.
- **Warum:** Saubere Paketstruktur, damit Imports und Tests überall gleich funktionieren.

### Tote Dateien entfernt
- **Was:** `backend/api.py`, `database/vector.py` und `backend/templates/base_template.py` wurden gelöscht.
- **Vorher:** Die Dateien lagen im Repo, wurden aber vom Programm nirgends verwendet.
- **Problem:** Ungenutzter Code verwirrt und zieht Abhängigkeiten (z. B. `langchain-chroma`) nach sich.
- **Nachher:** Nur noch Code, der tatsächlich läuft; `langchain-chroma` entfällt aus `requirements.txt`.
- **Warum:** Weniger Fläche für Fehler und eine ehrlichere Projektübersicht. Die Historie bleibt in Git erhalten.

### Konfigurierbares Modell (`backend/config.py`)
- **Was:** Modellname, Ollama-URL und Ausgabeordner kommen aus Umgebungsvariablen (`OLLAMA_MODEL`, `OLLAMA_BASE_URL`, `OUTPUT_DIR`), `.env.example` dokumentiert sie (nur als Übersicht; gesetzt werden sie in der Shell, z. B. per `export`, es wird keine `.env` geladen).
- **Vorher:** `llm_model.py` hatte Modell und URL fest im Code.
- **Problem:** Ein anderes Modell oder ein anderer Server erforderte eine Code-Änderung.
- **Nachher:** Defaults bleiben gleich (`ministral-3:3b`, `http://localhost:11434`, `output`), sind aber per Umgebung überschreibbar.
- **Warum:** Konfiguration gehört nicht in den Code; das Verhalten ohne Einstellungen ändert sich nicht.

### Gepinnte Abhängigkeiten
- **Was:** `requirements.txt` nennt exakte Versionen, Entwicklungswerkzeuge (pytest, ruff) stehen in `requirements-dev.txt`.
- **Vorher:** Pakete ohne Versionsangabe.
- **Problem:** Ein späteres Update kann das Projekt unbemerkt brechen; Ergebnisse sind nicht reproduzierbar.
- **Nachher:** Reproduzierbare Installation, `pandas` und `streamlit` stehen ausdrücklich drin.
- **Warum:** Gleiche Versionen lokal und in der CI.

### Test-Infrastruktur mit Fake-LLM
- **Was:** `tests/conftest.py` enthält ein regelbasiertes Fake-LLM (`RuleBasedFakeLLM`) und die Fixtures `fake_llm` und `tmp_output`; dazu Smoke-Tests.
- **Vorher:** Keine Tests; jeder Lauf hätte ein echtes Ollama-Modell gebraucht.
- **Problem:** Tests wären langsam, nicht deterministisch und ohne laufenden Ollama-Server unmöglich.
- **Nachher:** Das Fake-LLM antwortet anhand von Stichwörtern in der letzten Nachricht, es entsteht kein Netzwerkverkehr.
- **Warum:** Die Agenten-Logik lässt sich schnell und reproduzierbar testen, auch in der CI.

### CI, Dependabot, CODEOWNERS
- **Was:** `.github/workflows/ci.yml` ruft die wiederverwendbare Python-CI aus `cicd-standards` auf (Python 3.11); `dependabot.yml` für `pip` und `github-actions`; `CODEOWNERS`.
- **Vorher:** Keine automatische Prüfung.
- **Problem:** Fehler fallen erst beim manuellen Ausführen auf.
- **Nachher:** Jeder Pull Request läuft durch Lint (ruff, nur schwere Fehlerklassen) und pytest. `pyproject.toml` enthält Minimal-Metadaten, weil die CI bei vorhandener Datei `pip install .` ausführt.
- **Warum:** Frühe, automatische Rückmeldung; das Lint ist bewusst auf echte Fehler beschränkt, damit Jans Code nicht umformatiert werden muss.
