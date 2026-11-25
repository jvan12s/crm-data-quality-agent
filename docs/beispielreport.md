# Beispielreport

| | |
|---|---|
| Datum | 25.11.2026 |
| Modell | `ministral-3:3b` über Ollama (lokal, CPU) |
| Eingabe | `data/demo_kunden.csv` |
| KPIs | Churn Rate, ARPU, CLV, Aktive-Kunden-Quote |
| Fragestellung | „Welche Kundengruppen sollten wir priorisieren, und wo gibt es Auffälligkeiten?“ |
| Laufzeit | 228 s (Modell kalt, d. h. noch nicht im Speicher geladen) |
| Stand | nach den Korrekturen der Abschlussprüfung (Gruppenvergleiche über den Median) |

Der Report unten ist ein echter Lauf und wird unverändert wiedergegeben, auch mit den Schwächen des kleinen Modells (siehe Abschnitt „Grenzen“ im [README](../README.md)).

Worauf du beim Lesen achten kannst:

- **Die Zahlenprüfung schlägt zu Recht an:** „80 % ⚠ der Kunden“ ist falsch. Berechnet ist: 87,76 % der Kunden waren in den letzten 90 Tagen nicht aktiv (Aktive-Kunden-Quote 12,24 %).
- **Eine Schlussfolgerung ohne Beleg:** Die Zusammenfassung führt die Churn Rate insgesamt auf „besonders bei Basis-Kunden“ zurück. Die Churn Rate je Segment wird aber nicht berechnet. Diese Aussage kann die Zahlenprüfung nicht erkennen, weil sie keine neue Zahl enthält.
- **Die Zusammenfassung bricht mitten im Satz ab** („… inaktive Kunden (z“). Die Antwortlänge ist technisch begrenzt (`OLLAMA_NUM_PREDICT_ANALYSE`, Standard 400).

---

# Datenqualitäts- und KPI-Report

## Zusammenfassung (KI-generiert)

### **Priorisierung von Kundengruppen & Auffälligkeiten**

**Priorisierte Kundengruppen:**
- **Premium-Kunden** (66 Kunden) zeigen die höchste **Monatsumsatzdichte** (Median: **145,42 €**) und eine **tendenziell höhere Produktanzahl** (Median: 3,0 vs. Standard: 3,0, Basis: 2,0). Trotz mittlerer Einlagen (Median: **13.181 €**) sind sie wertvoll für Umsatzsteigerung.
- **Standard-Kunden** (212 Kunden) dominieren in **Einlagen** (Median: **8.112 €**), aber haben niedrigere Umsätze (Median: **79,72 €**). Hier könnte gezielte Bindung (z. B. Rabatte) sinnvoll sein.

**Auffälligkeiten:**
- **Churn Rate (21,05 %)** deutet auf hohe Abwanderung hin – besonders bei **Basis-Kunden** (Medianumsatz: **41,26 €**, geringere Bindung).
- **Aktive-Kunden-Quote (12,24 %)** zeigt, dass **80 % ⚠ der Kunden** seit über 1 Jahr inaktiv sind. **Aktivierungsmaßnahmen** (z. B. personalisierte Angebote) könnten hier helfen.
- **Ausreißer in Alter** (Min: 18, Max: 90) könnten Datenqualitätsprobleme (z. B. falsche Eingaben) verbergen.

**Empfehlung:**
- **Premium-Kunden** priorisieren für Upselling.
- **Standard-Kunden** mit Fokus auf Bindung (z. B. Treueprogramme).
- **Aktive Kampagnen** für inaktive Kunden (z

## Berechnete Kennzahlen

Datenbasis: 500 Zeilen, 10 Spalten.

| KPI | Wert | Einheit | Basis n | Formel |
|---|---|---|---|---|
| Churn Rate | 21,05 | % | 494 | Mittelwert der vorhandenen Kündigungs-Flags (0/1) × 100; fehlende Flags zählen nicht mit |
| ARPU | 86,78 | EUR/Monat | 500 | Mittelwert des Monatsumsatzes über alle Kunden mit Umsatzwert |
| CLV | 6.644,19 | EUR | 500 | Mittelwert aus Monatsumsatz × Monate seit Kundenbeginn bis Stichtag (bisheriger Kundenwert, keine Prognose); Monate = Tage / 30.4375; numerische Laufzeit-Spalte wird direkt als Monate interpretiert |
| Aktive-Kunden-Quote | 12,24 | % | 490 | Anteil der Kunden mit letzter Aktivität höchstens 90 Tage vor dem Stichtag × 100; Stichtag = späteste Aktivität in den Daten |

## Datenqualität: Befunde

- Fehlende Werte in 3 Spalten: einlagen_eur (25), letzte_aktivitaet (10), gekuendigt (6)
- Uneinheitliche Schreibweisen in 'kundensegment': 'Standard', 'standard', 'Basis', 'Basis ', 'Premium', 'premium'
- 8 exakte Duplikate gefunden
- Unplausible Ausreißer in Spalten: alter

## Durchgeführte Bereinigung

- Spalte 'kunde_seit' in Typ datetime umgewandelt
- Spalte 'letzte_aktivitaet' in Typ datetime umgewandelt
- Spalte 'gekuendigt' in Typ Int64 umgewandelt
- Hinweis: Das Sprachmodell lieferte bei der Werkzeugauswahl eine fehlerhafte Antwort; alle nötigen Bereinigungen wurden regelbasiert ausgeführt.
- 8 exakte Duplikate entfernt
- Schreibweisen in 'kundensegment' vereinheitlicht: 'standard' → 'Standard' (10 Zeilen)
- Schreibweisen in 'kundensegment' vereinheitlicht: 'Basis ' → 'Basis' (5 Zeilen)
- Schreibweisen in 'kundensegment' vereinheitlicht: 'premium' → 'Premium' (5 Zeilen)
- 2 unplausible Werte in 'alter' als fehlend markiert
- 10 fehlende Werte in 'letzte_aktivitaet' bewusst nicht ersetzt (geschützte Spalte)
- 6 fehlende Werte in 'gekuendigt' bewusst nicht ersetzt (geschützte Spalte)
- 2 fehlende Werte in 'alter' mit dem Median ersetzt
- 25 fehlende Werte in 'einlagen_eur' mit dem Median ersetzt

## Hinweise zur KI-Verarbeitung

- Das Sprachmodell lieferte bei „Werkzeugauswahl der Bereinigung“ eine fehlerhafte Antwort; stattdessen wurde das regelbasierte Verfahren genutzt.

## Nicht verifizierte Angaben

Diese Zahlen aus der KI-Zusammenfassung lassen sich nicht auf berechnete Werte, Befunde oder Bereinigungsschritte zurückführen (im Text mit ⚠ markiert):

- 80 %
