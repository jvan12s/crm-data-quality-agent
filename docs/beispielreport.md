# Beispielreport

| | |
|---|---|
| Datum | 25.11.2026 |
| Modell | `ministral-3:3b` über Ollama (lokal, CPU) |
| Eingabe | `data/demo_kunden.csv` |
| KPIs | Churn Rate, ARPU, CLV, Aktive-Kunden-Quote |
| Fragestellung | „Welche Kundengruppen sollten wir priorisieren, und wo gibt es Auffälligkeiten?“ |
| Laufzeit | 211 s (Modell kalt, d. h. noch nicht im Speicher geladen) |

Der Report unten ist ein echter Lauf und wird unverändert wiedergegeben, auch mit den Schwächen des kleinen Modells (siehe Abschnitt „Grenzen“ im [README](../README.md)).

---

# Datenqualitäts- und KPI-Report

## Zusammenfassung (KI-generiert)

### **Priorisierung von Kundengruppen & Auffälligkeiten**

**Priorisierte Kundengruppen:**
- **Premium-Kunden** (66 Kunde): Hohe **Monatsumsätze (178 €)** und **Produktanzahl (3,68)** – potenziell wertvoll für Bindung und Upselling.
- **Basis-Kunden** (222 Kunde): Geringere Einlagen (26.9k €), aber **niedriger Churn Rate (12,24 %)** – stabil, aber Umsatzpotenzial unternutzt.

**Auffälligkeiten:**
- **Bayern** hat extrem niedrige **Einlagen (8.8k €)** trotz ähnlichem Alter wie andere Regionen.
- **Churn Rate (21,05 %)** deutet auf Risikogruppen hin – besonders **Basis-Kunden** mit niedrigem Umsatz.
- **Aktive-Kunden-Quote (12,24 %)** zeigt, dass viele Kunden seit über einem Jahr inaktiv sind – **Marketing-Aktivitäten nötig**.

*Hinweis:* Datenqualität: Fehlende Werte in `gekuendigt` und `letzte_aktivitaet` könnten KPIs verfälschen.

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
