import csv
from langchain_core.messages import HumanMessage

def detect_delimiter(path: str) -> str:
    """
    Erkenne den Delimiter einer CSV-Datei.
    Fokussiert auf , und ;, kann aber erweitert werden.
    """
    with open(path, "r", newline="", encoding="utf-8") as f:
        sample = f.read(4096)  # kleines Sample
        f.seek(0)
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample, delimiters=",;")
        return dialect.delimiter
    


def select_outlier_columns(model, df) -> list[str]:
    columns = list(df.columns)
    # Optional: gleich numerische Spalten vorfiltern
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()

    prompt = f"""
Du bekommst die Spaltennamen eines DataFrames.

Spalten: {columns}

Numerische Spalten: {num_cols}

Aufgabe:
Wähle NUR die numerischen Spalten aus, in denen es sinnvoll ist,
Ausreißer mit Z-Score zu prüfen. 
Typische Beispiele:
- Beträge (Kontostand, Umsatz, Preis)
- Mengen (Anzahl Käufe, Klicks)
- kontinuierliche Kennzahlen (Score, Dauer)
Keine Ausreißerprüfung auf:
- IDs, Kundennummern
- Postleitzahlen, Codes
- reine Zähl-IDs oder Index-Spalten

Gib die Liste der ausgewählten Spalten als Python-Liste von Strings zurück.
Beispiel: ["account_balance", "product_count"]
"""

    resp = model.invoke([HumanMessage(content=prompt)])
    # Erwartet, dass das Modell eine gültige Python-Liste zurückgibt
    try:
        selected = eval(resp.content, {"__builtins__": {}}, {})
    except Exception:
        selected = num_cols  # Fallback: alle numerischen Spalten

    return [c for c in selected if c in num_cols]


def llm_judge_outliers(model, column_name: str) -> bool:
    """
    True => diese Ausreißer sind problematisch (also „echte“ Ausreißer)
    False => ungewöhnlich, aber plausibel (z.B. hoher Kontostand)
    """
  

    prompt = f"""
Du bist ein Datenqualitäts-Experte.

Eine numerische Spalte hat statistische Ausreißer (per Z-Score) ergeben.

Spaltenname: {column_name}
Beispiel-Ausreißerwerte: Spalte "age" > 200 = problematisch (Menschen werden nicht so alt)

Beurteile, ob diese Werte aus fachlicher Sicht wirklich problematisch sind
(z.B. Tippfehler, physikalisch unmöglich, völlig unplausibel)
oder ob sie einfach extreme, aber plausible Werte sind.

Beispiele:
- 'age' mit Werten 150, 200 => problematisch (Menschen werden nicht so alt).
- 'account_balance' mit 1_000_000 => plausibler Extremfall, nicht automatisch fehlerhaft.

Antwortformat NUR als 'problematisch' oder 'plausibel'.
"""

    resp = model.invoke([HumanMessage(content=prompt)])
    text = (resp.content or "").lower()
    return "problematisch" in text


