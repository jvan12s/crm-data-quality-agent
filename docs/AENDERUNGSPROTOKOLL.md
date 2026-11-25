# Änderungsprotokoll

Ausgangspunkt ist Commit `fdaa701` mit Jans Originalcode. Jede Änderung danach ist hier begründet, jeweils mit Was / Vorher / Problem / Nachher / Warum.

## Inhalt

- Task 1 – Projektgerüst, Konfiguration, Test-Infrastruktur, CI
- Task 2 – Eigene Demo-Daten
- Task 3 – Qualitätsprüfung
- Task 4 – Bereinigung
- Task 5 – KPI-Knoten
- Task 6 – Analyse und Report
- Task 6b – Robustheit gegen fehlerhafte KI-Antworten
- Task 6c – Verbesserungen nach dem ersten echten Lauf
- Task 7 – Oberfläche
- Task 7b – Feinschliff nach dem Live-Test
- Task 8 – Dokumentation
- Abschlussprüfung – Korrekturen
- Abschluss – Doku-Aktualisierung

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

## Task 2 – Eigene Demo-Daten

### Synthetischer CRM-Datensatz mit gezählten Fehlern
- **Was:** `scripts/generate_demo_data.py` erzeugt reproduzierbar (fester Seed) `data/demo_kunden.csv` mit 500 fiktiven Kunden plus 8 Duplikaten, also 508 Zeilen.
- **Vorher:** Das ursprüngliche Projekt nutzte externe Testdaten, die nicht veröffentlicht werden dürfen.
- **Problem:** Ohne eigene Daten ist das Projekt nicht öffentlich zeigbar und nicht nachvollziehbar testbar.
- **Nachher:** Der Datensatz enthält nur erfundene Werte (keine Namen, E-Mails, Telefonnummern, IBANs) und liegt eingecheckt im Repo; `tests/test_demo_data.py` prüft Form, Reproduzierbarkeit und alle Fehlerzahlen.
- **Warum:** Jeder kann das Projekt ohne Datenschutzrisiko ausprobieren, und die Tests laufen ohne externe Abhängigkeit.

### Bewusst eingebaute Fehler
- **Was:** 25 fehlende `einlagen_eur`, 10 fehlende `letzte_aktivitaet`, 6 fehlende `gekuendigt`, 15 Kleinschreibungen und 5× `"Basis "` mit Leerzeichen im Segment, 2× `alter = 230`, 3× `einlagen_eur = 2.500.000` (plausibler Extremwert), 8 exakte Duplikate.
- **Vorher:** Die Fehler der alten Daten waren weder gezählt noch dokumentiert.
- **Problem:** Eine Qualitätsprüfung lässt sich nur bewerten, wenn bekannt ist, was sie finden muss.
- **Nachher:** Jeder Fehler sitzt auf einer eigenen Zeile, die Duplikate stammen nur aus fehlerfreien Zeilen; nach dem Entfernen der Duplikate bleiben die übrigen Fehlerzahlen unverändert.
- **Warum:** Spätere Tests für Prüfung, Bereinigung und KPIs können gegen exakte Zahlen assertieren; der Extremwert prüft, dass der Agent nicht jeden Ausreißer löscht.

### Deutsches Schema
- **Was:** Spalten wie `kundensegment`, `bundesland`, `einlagen_eur`, `gekuendigt` sind deutsch benannt, Trennzeichen `;`, UTF-8, Datum als `YYYY-MM-DD`.
- **Vorher:** Kein eigenes, einheitliches Schema.
- **Problem:** Englische Spaltennamen passen nicht zum deutschen CRM-Umfeld der Zielgruppe.
- **Nachher:** Das Schema entspricht typischen deutschen CSV-Exporten (Excel-kompatibel); `gekuendigt` korreliert plausibel mit wenigen Produkten und lange zurückliegender Aktivität.
- **Warum:** Realitätsnähe für das Portfolio, und die KPI-Analyse (Kündigungsquote) hat einen sichtbaren Zusammenhang zum Auswerten.

## Task 3 – Qualitätsprüfung

### Outlier-Wrapper repariert
- **Was:** `detect_outliers` ist jetzt eine normale Funktion; `checking_outliers_semantic` ist das Tool und ruft sie auf.
- **Vorher:** Der Wrapper `checking_outliers_semantic` gab `None` zurück, und `detect_outliers` war selbst ein `@tool`.
- **Problem:** Die Ausreißerprüfung lieferte nie ein Ergebnis, und ein Tool, das ein anderes Tool aufruft, ist unnötig kompliziert.
- **Nachher:** Der Wrapper gibt das Ergebnis zurück, inklusive der Liste `outlier_columns` mit den als problematisch bewerteten Spalten.
- **Warum:** Die Ausreißer-Spalten braucht die Bereinigung später, und so ist die Logik einzeln testbar.

### Ergebnis-Aggregation statt "low"-Suche
- **Was:** `merge_check_results` fasst alle Tool-Ergebnisse zusammen; "low", sobald irgendein Check "low" meldet.
- **Vorher:** Die Qualität hing davon ab, ob das Wort "low" im LLM-Antworttext vorkommt.
- **Problem:** Ein Substring-Test ist zufällig (zum Beispiel "slowly" enthält "low"), und die Tool-Ergebnisse flossen gar nicht ein.
- **Nachher:** Qualität, `quality_result`, `issues` (ohne Duplikate) und `outlier_columns` kommen deterministisch aus den Tool-Ergebnissen.
- **Warum:** Dasselbe CSV muss immer dasselbe Ergebnis liefern, unabhängig von der Formulierung des Modells.

### Deterministischer Fallback und Pfad-Override
- **Was:** `check()` führt jedes Pflicht-Tool aus `REQUIRED_CHECKS` selbst aus, wenn das LLM es nicht aufgerufen hat, und setzt `csv_path` immer auf `state.raw_data`.
- **Vorher:** Es liefen nur die Tools, die das LLM zufällig wählte, mit dem Pfad, den es sich ausdachte.
- **Problem:** Lokale Modelle vergessen Tools oder erfinden Pfade, dann bleiben Fehler unentdeckt oder der Lauf bricht ab.
- **Nachher:** Die Tool-Schleife bleibt, aber alle vier Prüfungen laufen immer, auf der richtigen Datei.
- **Warum:** Die Prüfung ist damit vollständig, auch wenn das Modell schwach ist.

### NaN-Check durch Konsistenzprüfungen ersetzt
- **Was:** `checking_NaN_values` entfällt; neu sind `checking_inconsistent_categories` und `checking_duplicates`.
- **Vorher:** Es gab zwei fast gleiche Prüfungen auf fehlende Werte (`isnull` und `isna` sind dasselbe).
- **Problem:** Doppelte Arbeit, aber uneinheitliche Schreibweisen und Duplikate wurden nie gefunden.
- **Nachher:** Kategorien werden nach `strip().casefold()` gruppiert und Schreibvarianten gemeldet; exakte Duplikate werden gezählt.
- **Warum:** Das sind typische CRM-Fehler, die später Kennzahlen verfälschen würden.

### Toolnamen im Prompt
- **Was:** `check_template.py` nennt die vier Tools exakt beim Namen und verlangt kein "quality_result im State" mehr.
- **Vorher:** Der Prompt nannte `checking_outliers`, das Tool heißt aber anders, und `checking_NaN_values`.
- **Problem:** Ein Modell kann kein Tool aufrufen, das es unter diesem Namen nicht gibt.
- **Nachher:** Die Namen im Prompt stimmen mit den gebundenen Tools überein; zudem bekommt das LLM jetzt das berechnete Schema statt leerer State-Werte.
- **Warum:** Weniger Fehlaufrufe, und das Modell kennt die Daten, die es prüft.

### `eval` durch `ast.literal_eval`
- **Was:** `select_outlier_columns` parst die LLM-Antwort mit `ast.literal_eval`.
- **Vorher:** `eval` führte den Antworttext als Python-Code aus.
- **Problem:** Eine manipulierte oder fehlerhafte Modellantwort könnte beliebigen Code ausführen.
- **Nachher:** Nur Python-Literale (Listen, Strings) werden gelesen; alles andere fällt auf alle numerischen Spalten zurück.
- **Warum:** Modelloutput ist nicht vertrauenswürdig und darf nie als Code laufen.

### `read_csv_auto`
- **Was:** Alle `pd.read_csv`-Aufrufe in `backend/` nutzen `helper.read_csv_auto`.
- **Vorher:** Delimiter wurde erkannt, aber Encoding nicht behandelt.
- **Problem:** Excel-Exporte mit BOM ergeben eine Spalte `﻿kunden_id`, und cp1252-Dateien (Umlaute) brechen mit `UnicodeDecodeError`.
- **Nachher:** Lesen mit `utf-8-sig`, bei Fehler mit `cp1252`.
- **Warum:** Deutsche Excel-CSV-Exporte funktionieren so ohne manuelle Nacharbeit.

### State-Defaults
- **Was:** `DataReportState` hat für alle Felder Defaults und das neue Feld `outlier_columns`; der auskommentierte `initial_state`-Block ist entfernt.
- **Vorher:** `request`, `messages`, `quality`, `quality_result` und `issues` waren Pflichtfelder, `df_summary` und `inferred_types` hatten `None` bei falschem Typ.
- **Problem:** Jeder Test und jeder Aufruf musste alle Felder setzen; die Typen stimmten nicht.
- **Nachher:** `DataReportState(raw_data=pfad)` genügt, die Optional-Typen sind korrekt.
- **Warum:** Einfachere Nutzung und Tests, ehrlichere Typen.

## Task 4 – Bereinigung

### Feste Reihenfolge mit Fallback
- **Was:** `fix()` sammelt die Tool-Aufrufe des LLM nur und führt die Fixes in `FIX_ORDER` aus (Duplikate, Schreibweisen, Ausreißer, fehlende Werte); jedes durch die Daten nötige Tool läuft auch dann, wenn das LLM es nicht gewählt hat.
- **Vorher:** Die Tools liefen in der Reihenfolge, die das LLM ausgab, und nur, wenn es sie aufrief.
- **Problem:** Ein kleines lokales Modell wählt unzuverlässig; fehlende Werte vor Ausreißern zu behandeln hätte die als fehlend markierten Ausreißer nicht mehr erfasst.
- **Nachher:** Ob ein Fix nötig ist, prüft der Code selbst auf der Arbeitskopie (Duplikate, Schreibweisen, fehlende Werte, `outlier_columns`); erfundene Toolnamen werden ignoriert, Pfad und Spalten überschreibt der Knoten immer.
- **Warum:** Das Ergebnis ist reproduzierbar und hängt nicht von der Tagesform des Modells ab.

### Typumwandlung (`coerce_types`)
- **Was:** `coerce_types` kennt die Zieltypen `Int64`, `float64`, `string`, `boolean` und `datetime` und gibt Protokollzeilen zurück.
- **Vorher:** Der Rückgabewert war ein Dict mit dem Text "types coerced", der Typ `Int64` wurde gar nicht behandelt, der Prompt kannte `datetime` nicht.
- **Problem:** Eine Umwandlung mit `errors="coerce"` macht unlesbare Werte stillschweigend zu fehlenden Werten.
- **Nachher:** Würde eine Umwandlung vorhandene Werte vernichten, wird sie übersprungen und im Protokoll vermerkt; `datetime` ist im Prompt erlaubt.
- **Warum:** Eine falsche LLM-Typangabe darf keine Daten zerstören.

### Ausreißer als fehlend markieren statt löschen
- **Was:** `fix_outliers` setzt Werte mit |z| > 3 in den von der Prüfung gemeldeten Spalten auf fehlend.
- **Vorher:** Es wurden alle Zeilen mit IQR-Ausreißern in jeder numerischen Spalte gelöscht.
- **Problem:** Zeilen gingen unbemerkt verloren, auch plausible Extremwerte wie hohe Einlagen; Kappen auf die IQR-Grenze hätte aus "Alter 230" ein erfundenes "Alter 80" gemacht.
- **Nachher:** Keine Zeile wird gelöscht und nichts gekappt; der unplausible Wert wird als fehlend markiert und danach wie jeder andere fehlende Wert behandelt.
- **Warum:** Ein fehlender Wert ist ehrlich, ein erfundener nicht; die Kundenzeile mit ihren übrigen Angaben bleibt erhalten.

### Ausgabepfad und Rückgabewert
- **Was:** `fix()` schreibt nach `OUTPUT_DIR/<name>_bereinigt.csv` (UTF-8, gleicher Separator wie die Rohdatei, ohne Index) und gibt `processed_data`, `performed_action` und das neue Profil zurück.
- **Vorher:** Fester Pfad `Test_daten/`, und `state.processed_data` wurde direkt verändert.
- **Problem:** Der Ordner existierte nicht, der Pfad kam im Ergebnis nicht an, und der Zustand wurde als Nebenwirkung verändert.
- **Nachher:** Der Ordner wird bei Bedarf angelegt und zur Laufzeit aus der Konfiguration gelesen; der State bleibt unverändert.
- **Warum:** Die Rohdatei bleibt unangetastet und der nächste Knoten bekommt den Pfad über den State.

### Geschützte Spalten
- **Was:** `is_protected_column` schützt ID-, Ziel-/Flag- (z. B. `gekuendigt`) und Datumsspalten; `fix_missing_values` löscht oder imputiert sie nie, auch nicht über der Schwelle.
- **Vorher:** Eine fast leere Spalte wurde gelöscht, fehlende Werte wurden überall mit Median/Modus gefüllt.
- **Problem:** Ein erfundenes Kündigungs-Flag oder Datum verfälscht genau die Kennzahlen, die später berechnet werden.
- **Nachher:** Fehlende Werte dort bleiben stehen und das Protokoll sagt "bewusst nicht ersetzt (geschützte Spalte)"; der Docstring-Default der Schwelle stimmt jetzt mit 0.7 überein.
- **Warum:** Bei Zielgrößen ist "unbekannt" die richtige Information.

### Duplikate und Schreibweisen
- **Was:** Neue Tools `fix_duplicates` und `fix_inconsistent_categories`; bei Schreibweisen gewinnt die häufigste Variante (nach `strip()`).
- **Vorher:** Beide Befunde aus der Prüfung wurden nie behoben.
- **Problem:** "premium", "Premium" und "Basis " würden in Auswertungen als getrennte Segmente gezählt.
- **Nachher:** Das Protokoll nennt jede Änderung, z. B. `'premium' → 'Premium' (12 Zeilen)`; Varianten stehen in Anführungszeichen, sodass ein Leerzeichen am Ende sichtbar ist (auch im Befundtext der Prüfung).
- **Warum:** Gleiche Dinge müssen gleich geschrieben sein, und jede Änderung soll nachvollziehbar sein.

### cp1252-Dateien
- **Was:** Neue Funktion `read_csv_with_sep` gibt DataFrame und Separator zusammen zurück.
- **Vorher:** `detect_delimiter` wurde ein zweites Mal mit UTF-8 aufgerufen, nur um den Ausgabe-Separator zu bestimmen.
- **Problem:** Bei einer Datei in cp1252 mit Umlauten bricht das mit `UnicodeDecodeError` ab.
- **Nachher:** Der beim Lesen erkannte Separator wird wiederverwendet; auch cp1252-Eingaben laufen durch.
- **Warum:** Deutsche Excel-Exporte sind oft cp1252.

### Entfallener zweiter LLM-Aufruf und `fix_NaN_values`
- **Was:** Der zweite Aufruf `final_msg` und das Tool `fix_NaN_values` sind entfernt.
- **Vorher:** Nach den Tools wurde das LLM ein zweites Mal gefragt, die Antwort wurde nie benutzt; `fix_NaN_values` tat nichts, meldete aber "fix_missing_values" als erledigt.
- **Problem:** Unnötige Rechenzeit und ein Protokoll, das eine nicht stattgefundene Aktion behauptet.
- **Nachher:** Ein LLM-Aufruf je Knoten; das Protokoll enthält nur Aktionen, die wirklich Daten geändert haben.
- **Warum:** Weniger Aufrufe bei lokalem Modell und ein ehrliches Protokoll.

## Task 5 – KPI-Knoten

### Deterministischer KPI-Knoten
- **Was:** Neuer Knoten `kpi` (`backend/agents/kpi_agent.py`) berechnet alle Zahlen des Reports mit pandas: Basisgrößen, Statistik je numerischer Spalte (ohne ID-/Flag-/Datumsspalten), Kategorien-Zählungen, Mittelwerte je Kategorie, Aktualität und die Standard-KPIs.
- **Vorher:** Das LLM bekam nur ein Textprofil und sollte daraus selbst Zahlen nennen.
- **Problem:** Ein lokales Sprachmodell rechnet unzuverlässig und kann Zahlen erfinden, ohne dass es auffällt.
- **Nachher:** Alle Zahlen stammen aus pandas; das LLM formuliert später nur noch um, und eine Prüfung kann jede genannte Zahl dagegen abgleichen.
- **Warum:** Zahlen müssen nachrechenbar sein, Sprache darf das LLM übernehmen.

### KPI-Katalog statt LLM-Rechnung
- **Was:** `backend/kpi_catalog.py` definiert sechs Standard-KPIs (Churn Rate, ARPU, CLV, Aktive-Kunden-Quote, Produkte pro Kunde, Durchschnittsalter) mit Aliasen, Einheit und Formel; die Spalten werden per Regex auf den Spaltennamen erkannt.
- **Vorher:** `state.kpi` war eine Liste von Wunschbegriffen, die niemand berechnet hat.
- **Problem:** Fehlt eine Spalte oder ist der Begriff unbekannt, hätte das LLM trotzdem eine Zahl geliefert.
- **Nachher:** Jede KPI hat `berechenbar`, `grund` und `formel`; fehlt die Spalte, steht dort "keine passende Spalte gefunden" statt einer Zahl.
- **Warum:** "Nicht berechenbar, weil …" ist ehrlicher als eine plausibel klingende Schätzung.

### CLV-Definition
- **Was:** CLV = Mittelwert aus Monatsumsatz × Monate seit Kundenbeginn bis zum Stichtag; Stichtag ist das späteste Aktivitätsdatum der Daten (sonst der späteste Kundenbeginn), Monate = Tage / 30.4375.
- **Vorher:** Es gab keine Definition.
- **Problem:** "CLV" wird oft als Prognose verstanden; diese Zahl ist keine.
- **Nachher:** Es ist der bisherige, historische Kundenwert und steht so in der Formel der KPI; Zeilen mit Beginn nach dem Stichtag zählen nicht mit.
- **Warum:** Eine Prognose bräuchte Annahmen zu Kündigung und Zukunft, die in den Daten nicht stehen.

### Graph-Umbau und State-Feld
- **Was:** Neue Kanten `preprocess → kpi → analysis`, die bedingte Kante von `Check` führt bei "high" jetzt nach `kpi`; `DataReportState` hat das Feld `kpi_results` (Standard `None`).
- **Vorher:** `Check` (high) ging direkt zu `analysis`, es gab keinen Platz für berechnete Zahlen.
- **Problem:** Der Report hätte bei sauberen und bereinigten Daten unterschiedliche Grundlagen gehabt.
- **Nachher:** Beide Pfade laufen über `kpi`, das auf der bereinigten Datei (sonst der Rohdatei) rechnet und den State nicht verändert.
- **Warum:** Ein gemeinsamer Zahlenstand für beide Pfade; der Report-Knoten (Task 6) bekommt `kpi_results` aus dem State.

### Fix-Runde 1: einspaltige CSV
- **Was:** `detect_delimiter` fängt `csv.Error` ab und nimmt `;`, wenn die Kopfzeile eines enthält, sonst `,`.
- **Vorher:** Eine CSV mit nur einer Spalte brach mit "Could not determine delimiter" ab.
- **Problem:** Der Sniffer braucht mindestens ein Trennzeichen im Text, um zu raten.
- **Nachher:** Auch einspaltige Dateien lassen sich lesen und liefern lauter "nicht berechenbar".
- **Warum:** Ein Randfall darf den Lauf nicht beenden.

### Fix-Runde 1: CLV mit numerischer Laufzeit
- **Was:** Ist die Beginn-Spalte numerisch (z. B. `tenure`), gelten die Werte direkt als Monate; Datumsspalten werden wie bisher in Monate umgerechnet; sonst "nicht berechenbar" mit Grund.
- **Vorher:** Ganze Zahlen wurden als Datum von 1970 gelesen und ergaben einen CLV von 0.
- **Problem:** Eine falsche, aber berechenbar wirkende Zahl.
- **Nachher:** Die Annahme steht in der `formel` ("numerische Laufzeit-Spalte wird direkt als Monate interpretiert").
- **Warum:** Laufzeit-Spalten sind in CRM-Daten meist Monatszahlen.

### Fix-Runde 1: strengeres KPI-Matching
- **Was:** `match_kpi` nimmt erst Gleichheit, danach nur noch ganze Wörter und erst ab 4 Zeichen; "age" und "alter" sind Aliase des Durchschnittsalters.
- **Vorher:** Jeder Teilstring zählte, z. B. "age" traf ARPU ("aver**age**").
- **Problem:** Falsche KPI-Zuordnung ohne Hinweis.
- **Nachher:** Einzelne Wörter wie "user" oder "kunde" treffen keine KPI; "wie hoch ist die churn rate?" trifft die Churn Rate.
- **Warum:** Lieber keine Zuordnung als eine falsche.

### Fix-Runde 2: Ganzzahl-Datum und Satzzeichen
- **Was:** Eine ganzzahlige Beginn-Spalte mit Werten zwischen 19000101 und 21001231 wird als Datum (`YYYYMMDD`) gelesen, sonst als Monate; `match_kpi` zerlegt Anfrage und Aliase mit `\w+` in Wörter.
- **Vorher:** `20240101` galt als Laufzeit von gut 20 Millionen Monaten; "Was ist der ARPU?" und "kündigungsquote?" fanden keine KPI.
- **Problem:** Absurde Zahl mit `berechenbar=True`; Satzzeichen blockierten die Zuordnung.
- **Nachher:** Der CLV bleibt plausibel, und Satzzeichen stören nicht mehr (Umlaute bleiben erhalten).
- **Warum:** Datumsangaben als Ganzzahl sind in CRM-Exporten üblich; Nutzer schreiben Fragen mit Fragezeichen.

## Task 6 – Analyse und Report

### Report-Knoten liefert einen echten Report
- **Was:** `report` baut mit `backend/report_builder.py` einen festen Markdown-Report: Titel, KI-Zusammenfassung, Tabelle der berechneten Kennzahlen (KPI | Wert | Einheit | Basis n | Formel), nicht berechenbare KPIs mit Grund, Befunde, Bereinigungsschritte und nicht verifizierte Angaben.
- **Vorher:** `report` gab `None` zurück; der einzige "Report" war der freie LLM-Text aus `analysis`.
- **Problem:** Am Ende der Pipeline stand kein Ergebnis, und alle Zahlen hingen am Modell.
- **Nachher:** Tabelle, Befunde und Bereinigung kommen direkt aus dem State; nur die Zusammenfassung stammt vom LLM. Der Report entsteht auch ohne KPI-Ergebnisse oder ohne LLM-Text.
- **Warum:** Zahlen, die direkt aus dem Code kommen, sind immer richtig; das LLM wird nur noch für den Fließtext gebraucht.

### Analyse nur auf berechneten Zahlen
- **Was:** `analysis` schickt dem LLM die Fragestellung, `kpi_results` als JSON, die Befunde und die Bereinigungsschritte; der Prompt ist jetzt deutsch und verlangt, nur Zahlen aus dem Input zu nutzen und nicht berechenbare KPIs mit Grund zu nennen. Das Ergebnis steht im neuen State-Feld `analysis_text`, Code-Fences am Anfang und Ende werden entfernt.
- **Vorher:** Der Prompt enthielt Schema, Zusammenfassung und Profil der Rohdaten (in der aktuellen Pipeline leer) und ließ das Modell selbst rechnen; die Antwort landete in `report`.
- **Problem:** Ein kleines Modell rechnet unzuverlässig und erfindet dann Zahlen, die plausibel aussehen.
- **Nachher:** Das Modell beschreibt und gewichtet nur noch Zahlen, die der KPI-Knoten exakt berechnet hat.
- **Warum:** Rechnen ist Aufgabe des Codes, Formulieren die des Modells.

### Zahlenprüfung: markieren statt löschen
- **Was:** Jede Zahl der Zusammenfassung wird mit den Zahlen aus `kpi_results`, Befunden und Bereinigungsschritten verglichen. KPI-Werte gelten mit 1 % Toleranz oder gerundet als belegt, alle anderen Zahlen nur gerundet auf die im Text gezeigten Nachkommastellen; ×100 gilt nur für Anteile (≤ 1), ÷100 nur für Zahlen ohne `%`. Nicht belegte Zahlen bekommen ein ` ⚠` und stehen im Abschnitt "Nicht verifizierte Angaben"; ganze Zahlen 0–10, Jahreszahlen und Datumsangaben werden nicht geprüft.
- **Vorher:** Ob eine Zahl im Text stimmt, war nicht zu erkennen.
- **Problem:** Auch mit gutem Prompt erfindet ein 3B-Modell gelegentlich Zahlen.
- **Nachher:** Erfundene Zahlen bleiben im Text stehen, sind aber markiert; die Liste steht auch im State (`unverified_numbers`) und in der Konsole. ⚠ heißt: Die Zahl steht so in keinem berechneten Wert. Kein ⚠ heißt: Sie entspricht einem berechneten Wert (gerundet) – nicht zwingend dem, auf den sich der Satz bezieht (auf den Demo-Daten trifft das zufällig auf rund ein Drittel der Zahlen 11–99 zu, aber nur auf 2 % der Zahlen 100–999).
- **Warum:** Löschen würde Sätze zerstören und den Fehler verstecken, ein neuer LLM-Lauf würde die Laufzeit verdoppeln, ohne Erfolg zu garantieren. Markieren macht das Problem sichtbar und kostet keine Zeit.

### Skript `scripts/run_pipeline.py`
- **Was:** `python scripts/run_pipeline.py <csv> --kpi "Churn Rate, ARPU" --frage "…"` lässt den Graph laufen, druckt die Dauer je Knoten und die Gesamtdauer, schreibt `OUTPUT_DIR/report.md` und listet nicht verifizierte Zahlen.
- **Vorher:** Es gab keinen Weg, die ganze Pipeline von der Kommandozeile zu starten.
- **Problem:** Laufzeit und Ergebnis mit dem echten Modell ließen sich nicht reproduzierbar messen.
- **Nachher:** Ein Befehl für einen kompletten Lauf; die Zeiten zeigen, welcher Knoten wie lange braucht.
- **Warum:** Lokale kleine Modelle sind langsam, daher braucht es Messwerte, um gezielt zu sparen.

### Fix-Runde 1: strengere Zahlenprüfung
- **Was:** ×100 nur noch für Anteile (|x| ≤ 1), ÷100 nur ohne `%` im Text, 1 % Toleranz nur noch gegen KPI-Werte; alle übrigen Zahlen müssen gerundet exakt passen.
- **Vorher:** Jede der rund 250 Zahlen galt mit ×100, ÷100 und 1 % Toleranz als Beleg.
- **Problem:** Auf den Demo-Daten galten zufällig 22 % der Zahlen 100–999 und 31 % der Zahlen 1.000–9.999 als belegt, auch erfundene wie 4711.
- **Nachher:** Noch 2 % (100–999) bzw. 4 % (1.000–9.999); gerundete KPI-Werte wie "21 %" für 21,05 bleiben belegt.
- **Warum:** Ein fehlendes ⚠ soll mehr aussagen als "irgendwo gibt es eine ähnliche Zahl".

## Task 6b – Robustheit gegen fehlerhafte KI-Antworten

- **Was:** Neue Hilfsfunktion `safe_invoke` (`backend/helper.py`) für jeden LLM-Aufruf: Bei einer fehlerhaften Modellantwort (`ollama.ResponseError`, `JSONDecodeError`) liefert sie `None` und merkt sich einen deutschen Hinweis. Jeder Aufrufer fällt auf sein regelbasiertes Verhalten zurück (Prüf-/Bereinigungs-Tools laufen ohne Modellwahl, Spaltentypen `{}`, alle numerischen Spalten, Ausreißer "plausibel", Hinweistext statt KI-Zusammenfassung). Der Report zeigt die Hinweise im Abschnitt "Hinweise zur KI-Verarbeitung"; die Bereinigung vermerkt es zusätzlich in `performed_action`. Neues State-Feld `llm_warnings`.
- **Vorher:** Jeder `invoke`-Aufruf war ungeschützt.
- **Problem:** Im ersten echten Lauf mit dem lokalen Modell brach der Knoten `preprocess` nach 185 s ab (`invalid character ',' after object key`): Das Modell hatte kaputtes Tool-Call-JSON erzeugt, und die ganze Pipeline war verloren.
- **Nachher:** Die Pipeline läuft durch und liefert einen vollständigen Report, auch wenn jeder LLM-Aufruf scheitert; im Report steht, welcher Schritt regelbasiert ersetzt wurde.
- **Warum:** Kein erneuter Versuch, weil jeder Aufruf auf der CPU lange dauert und das Modell denselben Fehler wiederholen kann; die deterministische Rückfalllogik liefert das vollständige Ergebnis ohnehin. Verbindungsfehler und ein fehlendes Modell (Status 404) werden bewusst nicht abgefangen: Dort hilft kein Fallback, der Nutzer muss "Ollama nicht erreichbar / Modell fehlt" sehen.

## Task 6c – Verbesserungen nach dem ersten echten Lauf

Anlass: Der erste echte Lauf mit `ministral-3:3b` dauerte 207,6 s (Prüfung 76,2 s, Bereinigung 30,9 s, Analyse 100,5 s). Außerdem sah das Plausibilitätsurteil nur Spaltennamen: Das Modell stufte `einlagen_eur` (2,5 Mio.), `anzahl_produkte` und `umsatz_monat_eur` als problematisch ein, und 23 echte Werte wurden als fehlend markiert und per Median ersetzt.

### A – Ausreißer-Urteil mit Werten, gebündelt
- **Was:** `llm_judge_outliers(model, candidates)` beurteilt alle Kandidatenspalten in einem einzigen LLM-Aufruf. Je Spalte enthält der Prompt Anzahl Werte, Median, 5.-/95.-Perzentil, Minimum/Maximum und bis zu 5 auffällige Werte (|z| > 3). Die Antwort ist eine JSON-Liste der problematischen Spalten; nur bekannte Spaltennamen zählen.
- **Vorher:** Ein Aufruf pro Spalte, der nur den Spaltennamen sah und mit „problematisch“/„plausibel“ antwortete.
- **Problem:** Ohne Werte kann das Modell nicht unterscheiden, ob 2,5 Mio. Einlagen plausibel oder ein Tippfehler sind; mehrere Aufrufe kosten auf der CPU zusätzlich Zeit.
- **Nachher:** Ein Aufruf mit Werten; „im Zweifel plausibel“. Unlesbare oder fehlende Antwort => keine Spalte problematisch, mit Hinweis im Report (Sammler `llm_warnings`).
- **Warum:** Das Urteil braucht die Datengrundlage; ein gebündelter Aufruf spart Zeit. Die bisherige Semantik „im Zweifel behalten“ bleibt erhalten. Die Signatur ändert sich (Liste statt Einzelspalte).

### B – Kürzerer KI-Text
- **Was:** Der Prompt verlangt höchstens 150 Wörter (vorher etwa 250). Zusätzlich begrenzt `analysis` die Antwortlänge technisch über `model.bind(options={"temperature": 0.0, "num_predict": …})`; Obergrenze aus `OLLAMA_NUM_PREDICT_ANALYSE` (Standard 400 Token).
- **Vorher:** Nur Prompt-Hinweis auf etwa 250 Wörter.
- **Problem:** Die Analyse war mit 100,5 s der längste Schritt; Erzeugungszeit wächst mit der Textlänge.
- **Nachher:** Kürzerer Text, harte Obergrenze. Bei Erreichen der Grenze kann der Text mitten im Satz enden.
- **Warum:** `ChatOllama` erlaubt `num_predict` pro Aufruf über `options`; so bleibt das gemeinsame Modell unverändert und nur die Analyse wird begrenzt. Da `options` die Konstruktor-Optionen ersetzt, wird die Temperatur 0 dort erneut gesetzt.

### C – Typerkennung per pandas
- **Was:** Neue deterministische Funktion `infer_column_types(df)` (Zieltypen `Int64`, `float64`, `string`, `datetime`; 0/1-Spalten bleiben `Int64`). `check()` nutzt sie standardmäßig; `infer_column_types_with_llm` bleibt erhalten und ist über `TYPE_INFERENCE=llm` (Standard `pandas`) wählbar. `.env.example` ergänzt.
- **Vorher:** Immer ein LLM-Aufruf für die Typerkennung.
- **Problem:** Zeitaufwand und Unsicherheit für eine Aufgabe, die sich aus den Daten eindeutig ableiten lässt.
- **Nachher:** Standardmäßig kein LLM-Aufruf; ISO-Datumsspalten (>= 95 % `YYYY-MM-DD`) werden als `datetime` erkannt.
- **Warum:** Schneller und reproduzierbar. Hinweis: C ersetzt damit einen LLM-Baustein standardmäßig, erhält ihn aber per Einstellung.

### D – Texte eindeutschen, Protokoll entrauschen
- **Was:** Befunde auf Deutsch: „Fehlende Werte in <k> Spalten: <spalte> (<n>), …“ und „Unplausible Ausreißer in Spalten: <a>, <b>“; die Hinweise von `fix_missing_values` ebenfalls. `coerce_types` protokolliert nur tatsächliche Änderungen (Typfamilie wechselt, z. B. Text => datetime, float => Int64); int64 => Int64, float64 => float64 und Text => string zählen nicht.
- **Vorher:** Englische Befundtexte; jede Spalte erzeugte eine Protokollzeile.
- **Problem:** Gemischtsprachiger Report und viel Rauschen im Bereinigungsprotokoll.
- **Nachher:** Deutscher Report, Protokoll nur mit echten Änderungen.
- **Warum:** Lesbarkeit für Fachanwender.

## Task 7 – Oberfläche

- **Was:** `frontend/app.py` ist die Vorführ-Oberfläche: Upload oder Button "Beispieldaten verwenden", Felder "Fragestellung" und "KPIs", Lauf über `app.stream(...)` mit Fortschrittsanzeige und Laufzeit je Knoten, Ergebnis in den Tabs "Report", "Kennzahlen" und "Datenqualität & Bereinigung", Downloads `report.md` und bereinigte CSV. Die Logik steht testbar in `frontend/ui_helpers.py`; die Knotennamen (`NODE_LABELS`) stehen einmal in `backend/node_labels.py` und werden auch von `scripts/run_pipeline.py` genutzt.
- **Vorher:** Die Eingaben wurden ignoriert (Fragestellung und KPI-Liste fest im Code), der Upload landete im Repo-Ordner `data/`, es gab keine Fortschrittsanzeige (nur `invoke`), und Fehler erschienen als Stacktrace.
- **Problem:** Ein Lauf dauert auf der CPU etwa 3-4 Minuten; ohne Fortschritt wirkt die Oberfläche eingefroren. Hochgeladene Kundendaten im Repo-Ordner sind außerdem ein Datenschutz- und Versionierungsrisiko.
- **Nachher:** Eingaben fließen in den Startzustand. Uploads liegen unter `<OUTPUT_DIR>/uploads/` mit bereinigtem Basisnamen (kein Pfad-Trick, Sonderzeichen werden zu `_`). Jeder Knoten meldet sich mit seiner Dauer, am Ende steht die Gesamtlaufzeit. Warnungen zu nicht verifizierten Zahlen stehen über dem Report, KI-Hinweise (`llm_warnings`) im Datenqualitäts-Tab. "Ollama nicht erreichbar" und "Modell nicht installiert" erscheinen als verständliche Meldung mit dem passenden `ollama pull`-Befehl. Die Kommandozeile nutzt jetzt dieselben Knotennamen.
- **Warum:** Die Fortschrittsanzeige macht die Wartezeit nachvollziehbar; die Hilfsfunktionen ohne Streamlit-Abhängigkeit sind einzeln testbar. Die Ergebnisse liegen in `st.session_state`, damit ein Klick auf einen Download-Button sie nicht löscht.

## Task 7b – Feinschliff nach dem Live-Test

Anlass: echte Fehlalarme im Live-Test mit `ministral-3:3b` (139 s): "26.900 €" (berechnet 26896,89) und "8.830 €" (berechnet 8826,63) wurden als nicht verifiziert markiert, in einem früheren Lauf auch "26.9k €".

### A – Zahlenprüfung
- **Was:** (1) Ganze Zahlen ab 1000 mit k >= 1 Endnullen gelten als belegt, wenn ein erlaubter Wert höchstens 0,5 · 10^k entfernt liegt (alle Quellen). (2) Mengensuffixe `k`, `Tsd.`, `Mio.` multiplizieren mit 1.000 bzw. 1.000.000; Toleranz = halbe gezeigte Dezimalstelle × Faktor; die Markierung steht hinter dem Suffix. (3) Leerzeichen (auch U+202F/U+00A0) als Tausendertrenner werden als eine Zahl gelesen.
- **Vorher:** Nur Rundung auf die im Text gezeigten Nachkommastellen; "26.900" gegen 26896,89 fiel durch, "26.9k" wurde als 26,9 gelesen, "50 000" als zwei Zahlen.
- **Problem:** Das kleine Modell rundet auf Zehner/Hunderter oder schreibt "k"; korrekte Werte wurden als verdächtig markiert und entwerteten den Warnhinweis.
- **Nachher:** 27.000 und 26.900 gelten gegen 26896,89 als belegt, 28.000 und 26.950 weiterhin nicht (zu weit weg gemessen an der gezeigten Genauigkeit).
- **Warum:** Die Toleranz folgt der Genauigkeit, die der Text selbst zeigt; erfundene Werte bleiben auffällig.

### B – Oberfläche
- **Was:** Seitentitel "CRM Data Quality Agent" mit Icon; Upload setzt den Beispieldaten-Merker zurück, zusätzlicher Button "Beispieldaten abwählen"; Hinweis "Ergebnis stammt vom letzten Lauf mit anderen Eingaben." bei geänderter Fragestellung, KPI-Liste oder Datei; bei einer Ausnahme zeigt der Status-Kasten "Analyse fehlgeschlagen" (Fehlerstatus) vor der Fehlermeldung.
- **Vorher:** Tab-Titel "Streamlit", Merker nicht zurücksetzbar, altes Ergebnis ohne Hinweis, Status "Analyse läuft …" auch nach einem Fehler.
- **Problem:** Irreführende Anzeige im Live-Test.
- **Nachher:** Anzeige entspricht dem tatsächlichen Zustand.
- **Warum:** Die beim Lauf gespeicherten Eingaben werden mit den aktuellen verglichen; kein zusätzlicher Zustand nötig.

## Task 8 – Dokumentation

- **Was:** `README.md` neu geschrieben (Pitch, Architektur als Mermaid-Diagramm, Quickstart, Tests, gemessene Laufzeit, Grenzen, Entstehung, englische Kurzfassung); `docs/beispielreport.md` (echter, unveränderter Lauf mit Kopfangaben), `docs/assets/demo.gif` (Aufnahme der Oberfläche) und ein Inhaltsverzeichnis für dieses Protokoll.
- **Vorher:** Das README bestand aus einer einzigen Zeile, es gab weder Beispielreport noch Demo-Aufnahme.
- **Problem:** Ohne Dokumentation ist das Projekt für Außenstehende (z. B. im Portfolio) weder verständlich noch nachvollziehbar, und die Grenzen des kleinen Modells blieben unausgesprochen.
- **Nachher:** Ein frischer Klon lässt sich nach dem README starten; Laufzeiten stehen mit Hardware-Angabe da, die Grenzen sind offen benannt, auch mit einem echten Fehler aus dem Beispielreport (falsch zugeordnete Kennzahl).
- **Warum:** Ehrliche Angaben aus echten Läufen sind glaubwürdiger als Werbeversprechen; der Beispielreport bleibt bewusst unredigiert. Die GIF-Datei wurde im Abschluss durch die finale Aufnahme ersetzt (siehe „Abschluss – Doku-Aktualisierung“).

## Abschlussprüfung – Korrekturen

Anlass: Die abschließende Prüfung des gesamten Branches fand Wege, auf denen das zentrale Versprechen brach (kein falscher Wert als „belegt“, keine stille Zerstörung von Daten). Jeder Punkt hat einen Test in `tests/test_abschlusspruefung.py`, der ohne die Korrektur fehlschlägt.

### I1 – Geschützte Spalten nie im Ausreißer-Pfad
- **Was:** `detect_outliers` filtert geschützte Spalten (ID, Ziel-/Flag-, Datumsspalten) aus den Kandidaten, bevor z-Score und Urteil laufen; `fix_outliers` prüft dasselbe noch einmal; `select_outlier_columns` liest die Antwort mit `_parse_name_list` und zeigt dem Modell nur numerische, nicht geschützte Spalten.
- **Vorher:** Eine Antwort in Code-Fences (```` ```python [...] ``` ````) war für `ast.literal_eval` unlesbar; der Fallback nahm alle numerischen Spalten, auch `gekuendigt`. Bei niedriger Churn-Quote haben die 1-Werte |z| > 3, und das Modell konnte sie als „unplausibel“ einstufen.
- **Problem:** Bei 4 % Churn wurden alle Kündigungen als fehlend markiert; die Churn Rate fiel von 4 % auf 0 % und stand trotzdem als berechneter Wert im Report.
- **Nachher:** `gekuendigt` bleibt unverändert, die Churn Rate bleibt 4,0 % (n = 400), egal was das Modell wählt oder urteilt.
- **Warum:** Geschützte Spalten waren bisher nur beim Auffüllen und Löschen geschützt; der Ausreißer-Pfad ist der dritte Weg, auf dem sie verändert werden konnten. Zwei Absicherungen, weil das Modell die Spaltenliste liefert.

### I2 – Deutsche Datumsformate
- **Was:** Neuer Helfer `helper.parse_dates`: Sehen mindestens 80 % der Werte wie `31.10.2026` aus, wird mit `%d.%m.%Y` gelesen, bei ISO (`2026-10-31…`) mit ISO-Format, sonst wie bisher. Genutzt in der KPI-Berechnung, in `infer_column_types` und in der Typumwandlung `coerce_types`.
- **Vorher:** pandas riet das Format; `05.10.2026` wurde zum 10. Mai, `31.10.2026` zu „kein Datum“. Die Typerkennung kannte nur ISO.
- **Problem:** Stichtag in der Zukunft (9.12.2026), Aktive-Kunden-Quote 25 % mit n = 4 statt 50 % mit n = 6, CLV mit falschen Monaten – alles als berechnet ausgewiesen.
- **Nachher:** Stichtag 31.10.2026, Aktive-Kunden-Quote 50 % (n = 6); die Spalte wird als `datetime` erkannt und ohne Vertauschung umgewandelt.
- **Warum:** CRM-Exporte aus deutschen Systemen nutzen fast immer `TT.MM.JJJJ`; ein festes Format verhindert stille Tag/Monat-Vertauschungen. Die YYYYMMDD-Ganzzahl-Logik aus Task 5 bleibt unverändert.

### I3 – Zahlenprüfung bei Prozenten
- **Was:** (a) Ganze Zahlen 0–10 werden mit `%` geprüft („5 %“). (b) Prozentangaben gelten nur durch KPI-Werte, Anteile (|x| ≤ 1) × 100 und Zahlen, die in Befunden/Bereinigung selbst mit `%` stehen, als belegt. (c) Ganze Zahlen ab 1000 ohne Nachkommastellen gelten auch abgeschnitten als belegt (23.417 für 23.417,51). (d) Die Endnullen-Toleranz beträgt höchstens 10 % des Textwerts.
- **Vorher:** Eine Prozentangabe galt als belegt, sobald irgendeine Zählung, ein Alter oder Mittelwert passte („90 %“ durch das Maximalalter 90); „5 %“ wurde gar nicht geprüft; „30.000 €“ galt gegen 26.896,89 als belegt, „23.417 €“ nicht.
- **Problem:** Gemessen auf einem Demo-Lauf galten 28 % zufälliger ganzzahliger Prozentangaben (11–99 %) als belegt – der Warnhinweis versprach mehr, als er hielt.
- **Nachher:** Derselbe Messwert liegt bei 4,7 % (Prozent mit einer Nachkommastelle: 6,5 % → 2,4 %). „37 %“, „5 %“, „90 %“ und „30.000“ werden markiert, „21 %“ (Churn 21,05), „12 %“ (Aktive-Quote 12,24), „23.417“ und „26.900“ nicht. Die Zusammenfassung im Beispielreport erzeugt keine neue Markierung.
- **Warum:** Eine Prozentangabe ist eine Aussage über einen Anteil; sie kann nur durch einen Anteil belegt sein. Die 10-%-Grenze hält die Rundungstoleranz bei sehr runden Zahlen in einem sinnvollen Rahmen.

### I4 – Absturzpfade durch Modellausgaben
- **Was:** `check()` übergibt den Prüfwerkzeugen nur noch `{"csv_path": …}` (wie `fix()`), die z-Score-Schwelle bleibt fest 3; `safe_invoke` fängt zusätzlich `OutputParserException` von LangChain ab.
- **Vorher:** Die Argumente des Modells wurden durchgereicht; `z_threshold: "hoch"` ließ die Prüfung mit einem Validierungsfehler abstürzen, eine niedrige Schwelle hätte die Ausreißer-Prüfung verfälscht. Eine `OutputParserException` brach den ganzen Lauf ab.
- **Problem:** Eine einzige fehlerhafte Modellantwort beendete die Analyse ohne Report.
- **Nachher:** Fehlerhafte Argumente werden ignoriert, die Parser-Ausnahme fällt mit derselben deutschen Warnung auf das regelbasierte Verfahren zurück. Verbindungsfehler und ein fehlendes Modell (404) werden weiterhin angezeigt.
- **Warum:** Das Modell entscheidet nur, *welche* Prüfung läuft, nicht *wie*; Schwelle und Pfad sind fachliche Festlegungen.

### I5 – Median je Kategorie
- **Was:** `je_kategorie[kategorie][spalte]` liefert je Ausprägung `{"mittelwert": …, "median": …}`; der Analyse-Prompt sagt: „Für Vergleiche zwischen Gruppen den Median verwenden; Mittelwerte können durch einzelne Extremwerte verzerrt sein.“
- **Vorher:** Nur Mittelwerte je Gruppe.
- **Problem:** Ein einzelner Kunde mit 2,5 Mio. € Einlagen hebt den Mittelwert seiner Gruppe stark an; das Modell zog daraus Gruppenvergleiche, die für typische Kunden nicht stimmen.
- **Nachher:** Beide Werte stehen zur Verfügung; die Zahlenprüfung liest sie automatisch mit (Quellen werden rekursiv gesammelt). Die Oberfläche liest `je_kategorie` nicht und musste nicht angepasst werden.
- **Warum:** Der Median ist gegen Ausreißer robust und passt zur Median-Imputation der Bereinigung.

### Kleinere Korrekturen
- **M1:** `find_inconsistent_categories` erkennt Textspalten über `is_object_dtype`/`is_string_dtype` und damit auch den neuen pandas-3-Datentyp `str`.
- **M2:** `_find` bevorzugt bei mehreren passenden Spalten numerische (z. B. `gekuendigt` vor `churn_grund`), für ARPU und CLV Spalten mit „monat“ im Namen (`umsatz_monat_eur` vor `umsatz_jahr_eur`). Für Datumsspalten (Aktivität, Kundenbeginn) gilt die Bevorzugung numerischer Spalten bewusst nicht.
- **M3:** `.streamlit/config.toml` schaltet die Nutzungsstatistik von Streamlit ab (`gatherUsageStats = false`).
- **M4:** README: Bereinigung vollständig beschrieben (Spalten mit mehr als 70 % fehlenden Werten werden entfernt, außer geschützte; Textspalten mit dem häufigsten Wert aufgefüllt), Grenzen der Zahlenprüfung aktualisiert, Median-Vergleich und abgeschaltete Telemetrie erwähnt.

## Abschluss – Doku-Aktualisierung

### Beispielreport, GIF, Laufzeiten und Grenzen auf den Endstand gebracht
- **Was:** `docs/beispielreport.md` und `docs/assets/demo.gif` stammen jetzt aus Läufen nach den Korrekturen der Abschlussprüfung (Beispielreport: 228 s, Modell kalt; GIF: 126 s, Modell warm). README-Laufzeiten und der Abschnitt „Grenzen“ wurden angepasst.
- **Vorher:** Beispielreport, GIF und Laufzeitangaben (131–139 s warm, 207–216 s kalt) stammten aus einem Stand vor den letzten Korrekturen; das GIF war eine vorläufige Aufnahme.
- **Problem:** Die Doku zeigte Ausgaben, die der fertige Code so nicht mehr erzeugt (z. B. Gruppenvergleiche über den Mittelwert), und beschrieb die Grenzen der Zahlenprüfung nur teilweise.
- **Nachher:** Laufzeiten warm 126–139 s, kalt 207–228 s. Der Beispielreport zeigt ein echtes ⚠ („80 %“), eine unbelegte Schlussfolgerung (Churn bei Basis-Kunden) und eine abgeschnittene Zusammenfassung. Die Grenzen nennen Zufallstreffer bei runden Zahlen, „100 %“/„0 %“, Leerzeichen als Tausendertrenner und die Längenbegrenzung.
- **Warum:** Eine Portfolio-Doku soll zeigen, was der Code wirklich tut, einschließlich seiner Schwächen.
