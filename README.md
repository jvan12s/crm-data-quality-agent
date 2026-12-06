# 🧹 CRM Data Quality Agent

Ein lokaler KI-Agent, der eine CRM-Kundendatei (CSV) auf Datenqualität prüft, bereinigt, Kennzahlen berechnet und daraus einen Report mit KI-Zusammenfassung schreibt. Alles läuft auf dem eigenen Rechner (LangGraph + Ollama), es verlassen keine Kundendaten das Gerät.

**Tech:** Python 3.11, LangGraph, LangChain, Ollama (`ministral-3:3b`), pandas, Streamlit, pytest, ruff

![Demo der Streamlit-Oberfläche](docs/assets/demo.gif)

> **Warum lokal?** CRM-Daten sind meist personenbezogen. Ein lokales Modell über Ollama braucht keine Cloud-API, keinen Auftragsverarbeitungsvertrag und keine Anonymisierung vorab. Der Preis ist ein kleineres Modell und eine längere Laufzeit (siehe [Grenzen](#grenzen)). Auch die Nutzungsstatistik von Streamlit ist abgeschaltet (`.streamlit/config.toml`).

## Architektur

```mermaid
flowchart LR
    A[Check<br/>Datenqualität prüfen] -->|Qualität niedrig| B[preprocess<br/>Daten bereinigen]
    A -->|Qualität hoch| C[kpi<br/>Kennzahlen berechnen]
    B --> C
    C --> D[analysis<br/>Ergebnisse formulieren]
    D --> E[report<br/>Report zusammenstellen]
```

Werkzeuge, die das Sprachmodell an den Knoten auswählen darf:

- **`Check`:** `checking_missing_values`, `checking_inconsistent_categories`, `checking_duplicates`, `checking_outliers_semantic`
- **`preprocess`:** `fix_duplicates`, `fix_inconsistent_categories`, `fix_outliers`, `fix_missing_values` (ausgeführt in dieser festen Reihenfolge)

## Was der Agent macht

- **Datenqualität prüfen (`Check`):** Das Modell wählt per Tool-Calling Prüfwerkzeuge aus. Gesucht werden fehlende Werte, uneinheitliche Schreibweisen, exakte Duplikate und Ausreißer (z-Score-Schwelle 3). Ob ein Ausreißer fachlich unplausibel ist, beurteilt das Modell anhand echter Werte. Ein Router entscheidet danach: niedrige Qualität führt in die Bereinigung, hohe direkt zu den Kennzahlen.
- **Daten bereinigen (`preprocess`):** Duplikate entfernen, Schreibweisen vereinheitlichen, unplausible Ausreißer als fehlend markieren, Spalten mit mehr als 70 % fehlenden Werten entfernen, fehlende Zahlen mit dem Median und fehlende Texte mit dem häufigsten Wert ersetzen. Jede Änderung steht im Report. Geschützte Spalten (IDs, Kündigungs-Flag, Datumsspalten wie die letzte Aktivität) werden nie entfernt, nie aufgefüllt und nie als Ausreißer behandelt.
- **Kennzahlen berechnen (`kpi`):** Rechnet die angefragten KPIs aus einem festen Katalog mit pandas, inklusive Formel und Datenbasis, dazu Mittelwert und Median je Gruppe (z. B. je Kundensegment). Datumsangaben im deutschen (31.10.2026) und im ISO-Format (2026-10-31) werden mit festem Format gelesen, Tag und Monat also nie vertauscht.
- **Ergebnisse formulieren (`analysis`):** Das Modell schreibt aus den fertigen Zahlen eine kurze Zusammenfassung zur Fragestellung. Gruppen soll es über den Median vergleichen, weil einzelne Extremwerte (z. B. ein Kunde mit 2,5 Mio. € Einlagen) den Mittelwert verzerren.
- **Report zusammenstellen (`report`):** Markdown-Report mit Zusammenfassung, Kennzahlen, Befunden, Bereinigungsprotokoll und Hinweisen zur KI-Verarbeitung. Ein fertiges Beispiel liegt in [docs/beispielreport.md](docs/beispielreport.md).

## Erst rechnen, dann formulieren

Kleine Sprachmodelle rechnen unzuverlässig. Deshalb berechnet pandas alle Kennzahlen deterministisch; das Modell bekommt nur die fertigen Werte und soll sie in Worte fassen. Danach prüft eine **Zahlenprüfung**, ob jede Zahl im KI-Text durch berechnete Werte oder Daten belegt ist. Nicht belegte Zahlen werden im Report mit ⚠ markiert; im [Beispielreport](docs/beispielreport.md) fängt sie so ein falsches „80 %“ ab. Die Toleranz richtet sich nach der Genauigkeit, die der Text selbst zeigt (z. B. gilt „26.900 €“ gegen 26.896,89 als belegt, „28.000 €“ nicht), bei runden Zahlen aber höchstens 10 % des genannten Werts („30.000 €“ belegt 26.896,89 nicht). Prozentangaben werden nur gegen KPI-Werte, Anteile (z. B. 0,31 → 31 %) und Prozentzahlen aus Befunden oder Bereinigung geprüft, nicht gegen Zählungen, Alter oder Mittelwerte; auch kleine Werte wie „5 %“ werden geprüft.

Liefert das Modell bei Prüfung oder Bereinigung eine fehlerhafte Antwort, führen regelbasierte Verfahren alle nötigen Prüfungen und Korrekturen aus. Scheitert der Aufruf für die Zusammenfassung, steht im Report ein deutscher Hinweis („KI-Zusammenfassung nicht verfügbar …“) und alle berechneten Kennzahlen bleiben erhalten. Verbindungsfehler und ein fehlendes Modell werden nicht verschluckt, sondern in der Oberfläche als klare Meldung gezeigt.

## Quickstart

Voraussetzungen: Python 3.11 und [Ollama](https://ollama.com).

```bash
ollama pull ministral-3:3b
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/generate_demo_data.py   # optional, die Daten sind schon im Repo
.venv/bin/streamlit run frontend/app.py
```

Dort entweder eine eigene CSV hochladen oder „Beispieldaten verwenden“ wählen, Fragestellung und KPIs eintragen und starten. Ohne Oberfläche geht es auch per Kommandozeile:

```bash
.venv/bin/python scripts/run_pipeline.py data/demo_kunden.csv \
    --kpi "Churn Rate, ARPU, CLV, Aktive-Kunden-Quote" \
    --frage "Welche Kundengruppen sollten wir priorisieren, und wo gibt es Auffälligkeiten?"
```

Der Report landet in `output/report.md`.

**Konfiguration** über Umgebungsvariablen, die du vor dem Start mit `export` setzt (es wird keine `.env` geladen). Alle Variablen und Defaults stehen in [.env.example](.env.example): `OLLAMA_MODEL`, `OLLAMA_BASE_URL`, `OUTPUT_DIR`, `OLLAMA_NUM_PREDICT_ANALYSE`, `TYPE_INFERENCE`.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

Die Tests nutzen ein regelbasiertes Fake-LLM und brauchen kein laufendes Ollama.

## Gemessene Laufzeit

Hardware: Intel-Mac (x86_64), 16 GB RAM, reine CPU-Inferenz, Python 3.11, Ollama mit `ministral-3:3b`. Gesamte Pipeline auf den Demo-Daten:

- **Modell bereits geladen:** 126 s, 131 s und 139 s
- **Modell kalt** (Modell noch nicht im Speicher): 207–228 s

Aufteilung der letzten Aufnahme (warm, 126 s gesamt):

| Schritt | Dauer |
|---|---|
| Datenqualität prüfen | ca. 54 s |
| Daten bereinigen | ca. 25 s |
| Kennzahlen berechnen | < 1 s |
| Ergebnisse formulieren | ca. 47 s |
| Report zusammenstellen | < 1 s |

Tipp: Vor einer Live-Demo einmal durchlaufen lassen, damit das Modell warm ist.

## Grenzen

- **Kleines Modell:** `ministral-3:3b` erzeugt manchmal fehlerhaftes Tool-Call-JSON. Das wird abgefangen, bei Prüfung und Bereinigung laufen regelbasierte Verfahren, und der Report weist darauf hin.
- **Zahlenprüfung prüft nur Zahlen, nicht Schlussfolgerungen:** Im [Beispielreport](docs/beispielreport.md) führt die Zusammenfassung die Churn Rate von 21,05 % „besonders“ auf Basis-Kunden zurück. Die Churn Rate je Segment wird aber nicht berechnet; die Aussage ist unbelegt, und die Prüfung kann sie nicht erkennen.
- **Ein ⚠ ist verlässlich, ein fehlendes ⚠ nicht:** Keine Markierung heißt nur, dass die Zahl zu *irgendeinem* berechneten Wert passt, nicht unbedingt zu dem gemeinten.
- **Fehlalarme möglich:** Abgeschnittene Zahlen gelten erst ab 1000 als belegt (23.417 für 23.417,51); kleinere abgeschnittene Werte (47 für 47,6) schlagen an. Sehr runde Zahlen, die mehr als 10 % neben dem berechneten Wert liegen, schlagen ebenfalls an. Zwei Zahlen, die nur ein Leerzeichen trennt (z. B. „5 100 Kunden“), liest die Prüfung als eine Zahl mit Tausendertrenner (5.100) und markiert sie womöglich fälschlich.
- **Zufallstreffer möglich:** Eine erfundene Zahl gilt als belegt, wenn sie zufällig zu irgendeinem berechneten Wert passt; bei Prozentangaben ist die Auswahl seit der Abschlussprüfung deutlich kleiner (siehe Änderungsprotokoll). Besonders anfällig sind sehr runde Zahlen (z. B. 30.000 oder 2.000) sowie „100 %“ und „0 %“, die oft als belegt gelten, weil es Anteile von 0/1-Spalten gibt.
- **Zusammenfassung kann mitten im Satz enden:** Die Antwortlänge ist begrenzt, ein längerer Text wird abgeschnitten (einstellbar über `OLLAMA_NUM_PREDICT_ANALYSE`, Standard 400).
- **Fester KPI-Katalog:** 6 KPIs (u. a. Churn Rate, ARPU, CLV, Aktive-Kunden-Quote).
- **Nur CSV** als Eingabeformat.
- **Laufzeit auf der CPU:** 126–139 s mit geladenem Modell, 207–228 s ohne (siehe oben).
- **Ausreißer-Plausibilität urteilt das LLM** (mit den Werten); z-Score-Schwelle 3.
- **Uploads bleiben** in `output/uploads`, bis du sie löschst.

## Entstehung

Die ursprüngliche Version (Dezember 2025 bis März 2026) war ein Lernprojekt zu LangGraph (StateGraph), Tool-Calling und lokalen LLMs. Sie arbeitete mit externen Testdaten, die nicht veröffentlicht sind; sie wurden durch einen generierten Demo-Datensatz ersetzt. Die Überarbeitung im November 2026 behob Fehler und ergänzte fehlende Bausteine (u. a. Tests, CI, Zahlenprüfung, Oberfläche). Jede Änderung ist in [docs/AENDERUNGSPROTOKOLL.md](docs/AENDERUNGSPROTOKOLL.md) begründet. Die Überarbeitung entstand mit KI-Unterstützung (Claude).

## Lizenz

MIT – siehe [LICENSE](LICENSE).

<details>
<summary>English summary</summary>

**CRM Data Quality Agent** is a local LangGraph agent that checks a CRM customer CSV for data quality problems (missing values, inconsistent categories, duplicates, outliers), cleans it, computes KPIs deterministically with pandas (churn rate, ARPU, CLV, active-customer rate) and writes a Markdown report with an LLM summary. The model (`ministral-3:3b` via Ollama) runs fully on the local machine, so no customer data leaves the device. A number check flags figures in the LLM text that are not backed by the computed values.

Run it with `streamlit run frontend/app.py` or `scripts/run_pipeline.py`. On an Intel Mac with 16 GB RAM (CPU only) a full run takes about 126-139 s with a warm model and 207-228 s with a cold one.

Limitations: the small model sometimes emits malformed tool calls (rule-based procedures take over in the check and cleaning steps; if the summary call fails, the report says so and keeps all computed KPIs), the number check validates numbers but not conclusions, the KPI catalog is fixed (6 KPIs), CSV only, CPU runtime. The original version (Dec 2025 - Mar 2026) was a learning project; the November 2026 revision was done with AI assistance (Claude), and is documented change by change in `docs/AENDERUNGSPROTOKOLL.md`. Licensed under MIT.

</details>
