import ast
import csv
import json
import re
import warnings

import pandas as pd
from langchain_core.exceptions import OutputParserException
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
    (z. B. kaputtes Tool-Call-JSON: ollama.ResponseError, JSONDecodeError oder
    OutputParserException von LangChain) plus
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
    except (json.JSONDecodeError, OutputParserException) as e:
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
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue  # nur Textspalten (object, "string" und der pandas-3-Typ "str")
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


_DE_DATE = r"^\d{1,2}\.\d{1,2}\.\d{4}$"   # 31.10.2026
_ISO_DATE_START = r"^\d{4}-\d{2}-\d{2}"      # 2026-10-31 (auch mit Uhrzeit)
_DATE_FORMAT_SHARE = 0.8


def date_format(series: pd.Series) -> str | None:
    """
    Erkennt das Datumsformat einer Textspalte: "%d.%m.%Y" (deutsch) bzw. "ISO8601", wenn
    mindestens 80 % der nicht fehlenden Werte so aussehen; sonst None.
    """
    text = series.dropna().astype(str).str.strip()
    if text.empty:
        return None
    if text.str.match(_DE_DATE).mean() >= _DATE_FORMAT_SHARE:
        return "%d.%m.%Y"
    if text.str.match(_ISO_DATE_START).mean() >= _DATE_FORMAT_SHARE:
        return "ISO8601"
    return None


def parse_dates(series: pd.Series) -> pd.Series:
    """
    Wandelt eine Spalte in Datumswerte um; nicht lesbare Werte werden NaT.
    Deutsche (31.10.2026) und ISO-Daten werden mit festem Format gelesen, damit Tag und Monat
    nie vertauscht werden. Sonst entscheidet pandas wie bisher (Warnung lokal unterdrückt).
    """
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    fmt = date_format(series)
    if fmt is not None:
        return pd.to_datetime(series.astype("string").str.strip(), format=fmt, errors="coerce")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return pd.to_datetime(series, errors="coerce")


def select_outlier_columns(model, df) -> list[str]:
    columns = list(df.columns)
    # Nur numerische, nicht geschützte Spalten (IDs, Ziel-/Flag-, Datumsspalten nie prüfen)
    num_cols = [c for c in df.select_dtypes(include=["number"]).columns
                if not is_protected_column(c, df[c])]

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
        return num_cols  # Fallback: alle numerischen, nicht geschützten Spalten
    # Liste aus der Antwort lesen (reine Liste, Code-Fence oder Liste im Fließtext)
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    selected = _parse_name_list(content)
    if selected is None:
        selected = num_cols  # Fallback: alle numerischen, nicht geschützten Spalten

    return [c for c in selected if c in num_cols]


def _fmt(value) -> str:
    """Zahl für den Prompt: ganzzahlige Werte ohne Nachkommastelle und ohne Exponent (2500000)."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if f == int(f):
        return str(int(f))
    return f"{f:.4f}".rstrip("0").rstrip(".")


def _parse_name_list(text: str) -> list | None:
    """Liest eine Liste aus der Modellantwort (reines JSON, Code-Fence oder Liste im Fließtext)."""
    raw = (text or "").strip()
    match = re.search(r"\[.*?\]", raw, flags=re.DOTALL)
    if not match:
        return None
    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(match.group(0))
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, list):
            return parsed
    return None


def llm_judge_outliers(model, candidates: dict[str, dict]) -> list[str]:
    """
    Beurteilt alle Kandidatenspalten in EINEM LLM-Aufruf anhand ihrer Werte.
    candidates: Spalte -> {"anzahl", "median", "p05", "p95", "min", "max", "auffaellige_werte"}.
    Gibt die Spalten zurück, deren Ausreißer problematisch sind (Tippfehler, unmöglich).
    Plausible Extremwerte, eine unlesbare oder fehlende Antwort => Spalte bleibt unbeanstandet.
    """
    if not candidates:
        return []

    blocks = []
    for col, c in candidates.items():
        auffaellig = ", ".join(_fmt(v) for v in c.get("auffaellige_werte", []))
        blocks.append(
            f"- Spalte \"{col}\": {c.get('anzahl')} Werte, Median {_fmt(c.get('median'))}, "
            f"5.-Perzentil {_fmt(c.get('p05'))}, 95.-Perzentil {_fmt(c.get('p95'))}, "
            f"Minimum {_fmt(c.get('min'))}, Maximum {_fmt(c.get('max'))}, "
            f"auffällige Werte (|z| > 3): {auffaellig}"
        )
    prompt = f"""
Du bist ein Datenqualitäts-Experte.

Bei den folgenden numerischen Spalten hat ein Z-Score-Test auffällige Werte gefunden.
Unten stehen je Spalte die Kennzahlen und die auffälligen Werte.

{chr(10).join(blocks)}

Entscheide für jede Spalte, ob die auffälligen Werte problematisch oder plausibel sind:
- problematisch = fachlich oder physikalisch unmöglich oder ein offensichtlicher Tippfehler
  (z. B. Alter 230, negative Anzahl).
- plausibel = selten, aber möglich (z. B. sehr hohe Einlagen eines Vermögenskunden, viele Produkte).
Im Zweifel plausibel.

Antworte NUR mit einer JSON-Liste der Spaltennamen, deren Werte problematisch sind,
z. B. ["alter"]. Sind alle Werte plausibel, antworte mit [].
"""

    resp = safe_invoke(model, [HumanMessage(content=prompt)], context="Bewertung der Ausreißer")
    if resp is None:
        return []  # im Zweifel behalten (Hinweis liegt bereits im Sammler)
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    parsed = _parse_name_list(content)
    if parsed is None:
        _LLM_WARNINGS.append(
            "Das Sprachmodell lieferte bei „Bewertung der Ausreißer“ eine nicht lesbare Antwort; "
            "alle Ausreißer wurden als plausibel behandelt."
        )
        return []
    return [col for col in candidates if col in parsed]
