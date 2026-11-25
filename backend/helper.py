import ast
import csv
import json

import pandas as pd
from langchain_core.messages import HumanMessage
from ollama import ResponseError

# Sammelstelle für Hinweise zu fehlerhaften LLM-Antworten. Jeder Knoten leert sie beim Start
# (take_llm_warnings) und gibt sie am Ende als State-Feld `llm_warnings` zurück.
_LLM_WARNINGS: list[str] = []


def take_llm_warnings() -> list[str]:
    """Gibt die gesammelten Hinweise zurück und leert die Sammelstelle."""
    taken = list(_LLM_WARNINGS)
    _LLM_WARNINGS.clear()
    return taken


def safe_invoke(llm, messages, *, context: str):
    """
    Ruft das LLM auf und gibt die Antwort zurück, bei fehlerhafter Modellantwort None
    (z. B. kaputtes Tool-Call-JSON: ollama.ResponseError oder JSONDecodeError) plus
    einen deutschen Hinweis in der Sammelstelle.
    Verbindungsfehler und ein fehlendes Modell (Status 404) werden bewusst NICHT
    abgefangen, damit die Oberfläche sie anzeigen kann.
    """
    try:
        return llm.invoke(messages)
    except ResponseError as e:
        if e.status_code == 404:
            raise
        reason = e.error
    except json.JSONDecodeError as e:
        reason = str(e)
    print(f"LLM-Antwort fehlerhaft ({context}): {reason}")
    _LLM_WARNINGS.append(
        f"Das Sprachmodell lieferte bei „{context}“ eine fehlerhafte Antwort; "
        "stattdessen wurde das regelbasierte Verfahren genutzt."
    )
    return None

def detect_delimiter(path: str, encoding: str = "utf-8") -> str:
    """
    Erkenne den Delimiter einer CSV-Datei.
    Fokussiert auf , und ;, kann aber erweitert werden.
    """
    with open(path, "r", newline="", encoding=encoding) as f:
        sample = f.read(4096)  # kleines Sample
        f.seek(0)
        try:
            return csv.Sniffer().sniff(sample, delimiters=",;").delimiter
        except csv.Error:
            # z. B. Datei mit nur einer Spalte: Kopfzeile entscheidet
            header = sample.splitlines()[0] if sample else ""
            return ";" if ";" in header else ","


def read_csv_with_sep(path: str) -> tuple[pd.DataFrame, str]:
    """
    Wie read_csv_auto, gibt aber zusätzlich den erkannten Delimiter zurück,
    damit beim Schreiben derselbe Separator benutzt werden kann (auch bei cp1252-Dateien).
    """
    try:
        sep = detect_delimiter(path, "utf-8-sig")
        return pd.read_csv(path, sep=sep, encoding="utf-8-sig"), sep
    except UnicodeDecodeError:
        sep = detect_delimiter(path, "cp1252")
        return pd.read_csv(path, sep=sep, encoding="cp1252"), sep


def read_csv_auto(path: str) -> pd.DataFrame:
    """
    Liest eine CSV mit automatisch erkanntem Delimiter.
    Encoding: utf-8-sig (entfernt ein BOM), bei UnicodeDecodeError cp1252.
    """
    return read_csv_with_sep(path)[0]


def find_inconsistent_categories(df: pd.DataFrame) -> dict[str, list[list[str]]]:
    """
    Findet uneinheitliche Schreibweisen in Textspalten (max. 50 verschiedene Werte).
    Gruppiert nach strip().casefold(); Ergebnis: Spalte -> Liste von Gruppen,
    jede Gruppe ist die sortierte Liste ihrer (mindestens zwei) Roh-Schreibweisen.
    """
    found: dict[str, list[list[str]]] = {}
    for col in df.columns:
        series = df[col].dropna()
        if series.dtype != object and str(series.dtype) != "string":
            continue
        if series.nunique() > 50:
            continue
        groups: dict[str, set[str]] = {}
        for value in series.unique():
            groups.setdefault(str(value).strip().casefold(), set()).add(str(value))
        multi = [sorted(raw) for raw in groups.values() if len(raw) > 1]
        if multi:
            found[col] = multi
    return found


def zscore_outlier_mask(series: pd.Series, z_threshold: float = 3.0) -> pd.Series:
    """True für Werte mit |z| > z_threshold (z über die nicht fehlenden Werte, ddof=0)."""
    values = pd.to_numeric(series, errors="coerce")
    std = values.std(ddof=0)
    if not std or pd.isna(std):
        return pd.Series(False, index=series.index)
    return ((values - values.mean()) / std).abs() > z_threshold


_ID_NAMES = {"id", "kunden_id", "customer_id"}
_TARGET_PARTS = ("gekuendigt", "gekündigt", "churn", "kuendigung", "kündigung", "target")
_DATE_PARTS = ("datum", "date", "seit", "aktivitaet", "aktivität", "transaction")


def is_protected_column(name: str, series: pd.Series) -> bool:
    """
    Geschützte Spalten (ID, Ziel-/Flag-, Datumsspalten) werden bei der Bereinigung
    weder gelöscht noch imputiert, weil Kennzahlen und Zuordnung davon abhängen.
    """
    n = str(name).strip().lower()
    if n in _ID_NAMES or n.endswith("_id"):
        return True
    if any(part in n for part in _TARGET_PARTS):
        return True
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    return any(part in n for part in _DATE_PARTS)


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

    resp = safe_invoke(model, [HumanMessage(content=prompt)], context="Auswahl der Ausreißer-Spalten")
    if resp is None:
        return num_cols  # Fallback: alle numerischen Spalten
    # Erwartet, dass das Modell eine gültige Python-Liste zurückgibt
    try:
        selected = ast.literal_eval(resp.content)
        if not isinstance(selected, (list, tuple)):
            raise ValueError("keine Liste")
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

    resp = safe_invoke(model, [HumanMessage(content=prompt)], context=f"Ausreißer-Bewertung für Spalte {column_name}")
    if resp is None:
        return False  # wie bei unklarer Antwort: als plausibel behandeln
    text = (resp.content or "").lower()
    return "problematisch" in text


