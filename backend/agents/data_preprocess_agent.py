import pandas as pd
from pathlib import Path
from backend import config
from backend.agents.data_check_agent import create_df_profile
from backend.state import DataReportState 
from langchain_core.tools import tool
from backend.models.llm_model import model
from backend.templates.preprocess_template import preprocess_prompt
from langchain_core.messages import HumanMessage
from backend.helper import (
    find_inconsistent_categories,
    is_protected_column,
    parse_dates,
    read_csv_with_sep,
    safe_invoke,
    take_llm_warnings,
    zscore_outlier_mask,
)
from typing import Dict

# Feste Ausführungsreihenfolge der Fix-Tools (unabhängig von der Reihenfolge der LLM-Aufrufe)
FIX_ORDER: list[str] = [
    "fix_duplicates",
    "fix_inconsistent_categories",
    "fix_outliers",
    "fix_missing_values",
]


def _write(df: pd.DataFrame, path: str, sep: str) -> None:
    df.to_csv(path, index=False, sep=sep, encoding="utf-8")


def _to_boolean(series: pd.Series) -> pd.Series:
    mapping = {"true": True, "false": False, "1": True, "0": False, "1.0": True, "0.0": False,
               "ja": True, "nein": False, "yes": True, "no": False, "wahr": True, "falsch": False}
    mapped = series.map(lambda v: mapping.get(str(v).strip().lower()) if pd.notna(v) else pd.NA)
    return mapped.astype("boolean")


def _type_family(dtype) -> str:
    """Gröbere Typfamilie; int64 -> Int64, float64 -> float64 und Text -> string sind keine Änderung."""
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime"
    if pd.api.types.is_integer_dtype(dtype):
        return "int"
    if pd.api.types.is_float_dtype(dtype):
        return "float"
    return "string"


def coerce_types(processed_data: str, inferred: Dict[str, str]) -> list[str]:
    """
    Wandelt Spalten in die vom LLM vorgeschlagenen Zieltypen um
    (Int64, float64, string, boolean, datetime). Gibt Protokollzeilen zurück,
    aber nur für tatsächliche Änderungen (int64 -> Int64 u. Ä. bleibt unprotokolliert).
    Eine Umwandlung, die vorhandene Werte zerstören würde, wird übersprungen.
    """
    df, sep = read_csv_with_sep(processed_data)
    log: list[str] = []
    for col, t in (inferred or {}).items():
        if col not in df.columns:
            continue
        before = df[col].notna().sum()
        key = str(t).strip().lower()
        try:
            if key in ("int64", "integer"):
                new = pd.to_numeric(df[col], errors="coerce")
                try:
                    new = new.astype("Int64")
                except (TypeError, ValueError):
                    pass  # nicht ganzzahlig: bleibt Kommazahl
            elif key in ("float64", "float", "numeric"):
                new = pd.to_numeric(df[col], errors="coerce").astype("float64")
            elif key == "datetime":
                new = parse_dates(df[col])  # deutsche/ISO-Daten mit festem Format
            elif key == "boolean":
                new = _to_boolean(df[col])
            elif key == "string":
                new = df[col].astype("string")
            else:
                continue
        except (TypeError, ValueError) as e:
            log.append(f"Umwandlung von '{col}' in {t} übersprungen ({e})")
            continue
        if new.notna().sum() < before:
            log.append(f"Umwandlung von '{col}' in {t} übersprungen (Werte wären verloren gegangen)")
            continue
        changed = _type_family(df[col].dtype) != _type_family(new.dtype)
        df[col] = new
        if changed:
            log.append(f"Spalte '{col}' in Typ {t} umgewandelt")
    _write(df, processed_data, sep)
    return log


def _needs_missing_fix(path: str) -> bool:
    df, _ = read_csv_with_sep(path)
    return any(df[c].isna().any() for c in df.columns if not is_protected_column(c, df[c]))


def _needs_fix(name: str, path: str, outlier_columns: list[str]) -> bool:
    """Billige deterministische Erkennung auf der Arbeitskopie (kein Parsen von Issue-Texten)."""
    df, _ = read_csv_with_sep(path)
    if name == "fix_duplicates":
        return bool(df.duplicated().any())
    if name == "fix_inconsistent_categories":
        return bool(find_inconsistent_categories(df))
    if name == "fix_outliers":
        return bool(outlier_columns)
    if name == "fix_missing_values":
        return _needs_missing_fix(path)
    return False


def fix(state:DataReportState) -> dict:
    take_llm_warnings()  # Reste früherer Aufrufe verwerfen
    # Arbeitskopie in den Output-Ordner (Rohdatei bleibt unverändert)
    out_dir = Path(config.OUTPUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_df, sep = read_csv_with_sep(state.raw_data)
    processed_path = str(out_dir / f"{Path(str(state.raw_data)).stem}_bereinigt.csv")
    _write(raw_df, processed_path, sep)
    performed_action: list[str] = []

    # Fix datatypes before fixing other issues
    performed_action += coerce_types(processed_path, state.inferred_types or {})

    tools = {
        fix_duplicates.name: fix_duplicates,
        fix_inconsistent_categories.name: fix_inconsistent_categories,
        fix_outliers.name: fix_outliers,
        fix_missing_values.name: fix_missing_values,
    }   

    tools_list = list(tools.values())  # nur für model.bind_tools

    fix_llm = model.bind_tools(tools_list)
    messages = [HumanMessage(content= preprocess_prompt.format(csv_path=state.raw_data, issues = state.issues, processed_data= processed_path))]
    ai_msg = safe_invoke(fix_llm, messages, context="Werkzeugauswahl der Bereinigung")
    if ai_msg is None:
        performed_action.append(
            "Hinweis: Das Sprachmodell lieferte bei der Werkzeugauswahl eine fehlerhafte Antwort; "
            "alle nötigen Bereinigungen wurden regelbasiert ausgeführt."
        )

    # Tool-Aufrufe des LLM nur sammeln; erfundene Toolnamen werden ignoriert
    chosen: set[str] = {
        call["name"] for call in getattr(ai_msg, "tool_calls", None) or [] if call["name"] in tools
    }

    # Ausführung deterministisch in FIX_ORDER: vom LLM gewählt oder durch die Befunde nötig
    for name in FIX_ORDER:
        if name not in chosen and not _needs_fix(name, processed_path, state.outlier_columns):
            continue
        # Pfad (und Ausreißer-Spalten) nie dem LLM überlassen
        args = {"processed_data": processed_path}
        if name == "fix_outliers":
            args["columns"] = list(state.outlier_columns)
        result = tools[name].invoke(args)
        performed_action += result.get("performed_action", [])

    # profile bauen
    profile = create_df_profile(processed_path)
    schema = profile["df_schema"]
    summary = profile["df_summary"]
    profile_text = profile["df_profile"]

    return  { 
        "processed_data": processed_path,
        "performed_action": performed_action,
        "df_schema": schema,
        "df_summary": summary,
        "df_profile": profile_text,
        "llm_warnings": take_llm_warnings(),
        }


@tool
def fix_duplicates(processed_data: str) -> dict:
    """
    Removes exact duplicate rows from a CSV file.
    Args:
        processed_data: path of the csv file

    Returns:
        dict with "performed_action": list of log lines
    """
    df, sep = read_csv_with_sep(processed_data)
    n = int(df.duplicated().sum())
    if n:
        _write(df.drop_duplicates(), processed_data, sep)
        return {"performed_action": [f"{n} exakte Duplikate entfernt"]}
    return {"performed_action": []}


@tool
def fix_inconsistent_categories(processed_data: str) -> dict:
    """
    Unifies inconsistent spellings in text columns (e.g. "premium", "Premium ").
    The most frequent spelling (after strip) of each group becomes the target value.
    Args:
        processed_data: path of the csv file

    Returns:
        dict with "performed_action": list of log lines
    """
    df, sep = read_csv_with_sep(processed_data)
    log: list[str] = []
    for col, groups in find_inconsistent_categories(df).items():
        for variants in groups:
            counts = df[col].map(lambda v: str(v).strip() if pd.notna(v) else v)[df[col].isin(variants)].value_counts()
            top = counts.max()
            target = sorted(v for v, c in counts.items() if c == top)[0]
            for variant in variants:
                if variant == target:
                    continue
                mask = df[col] == variant
                n = int(mask.sum())
                df.loc[mask, col] = target
                log.append(
                    f"Schreibweisen in '{col}' vereinheitlicht: '{variant}' → '{target}' ({n} Zeilen)"
                )
    if log:
        _write(df, processed_data, sep)
    return {"performed_action": log}


@tool
def fix_missing_values(processed_data: str,
                       col_threshold: float = 0.7) -> dict:
    """
    Fix missing values in a CSV file.

    Strategy:
    - Drop columns with > col_threshold fraction of missing values.
    - For remaining numeric columns: impute missing values with the column median.
    - For remaining non-numeric columns: impute missing values with the most
      frequent value (mode).
    - Protected columns (IDs, target/flag columns, date columns) are never
      dropped and never imputed.

    Args:
        processed_data: Path to the CSV file to clean.
        col_threshold: Maximum allowed fraction of missing values per column
                       before the column is dropped (default: 0.7).

    Returns:
        dict with:
        - "quality_result": bool (True if missing values handled successfully)
        - "quality": str ("high" after imputation)
        - "issues": Optional[list[str]] (notes about dropped columns)
        - "processed_data": str (path to the cleaned CSV file)
        - "performed_action": list[str] (German log lines)
    """
    df, sep = read_csv_with_sep(processed_data)

    issues: list[str] = []
    log: list[str] = []
    protected = [c for c in df.columns if is_protected_column(c, df[c])]
    for col in protected:
        n = int(df[col].isna().sum())
        if n:
            log.append(f"{n} fehlende Werte in '{col}' bewusst nicht ersetzt (geschützte Spalte)")

    # 1) Missing ratio per column
    missing_ratio = df.isna().mean()  # Series: col -> fraction of NaN 

    # 2) Drop columns with too many missing values (geschützte Spalten nie)
    cols_to_drop = [c for c in missing_ratio[missing_ratio > col_threshold].index if c not in protected]
    if cols_to_drop:
        df = df.drop(columns=cols_to_drop)
        issues.append(
            f"Spalten mit mehr als {col_threshold:.0%} fehlenden Werten entfernt: "
            + ", ".join(cols_to_drop)
        )
        for col in cols_to_drop:
            log.append(f"Spalte '{col}' entfernt (mehr als {col_threshold:.0%} fehlende Werte)")

    # 3) Separate numeric and non-numeric columns (ohne geschützte Spalten)
    num_cols = [c for c in df.select_dtypes(include=["number"]).columns if c not in protected]
    cat_cols = [c for c in df.columns.difference(num_cols) if c not in protected]

    # 4) Numeric columns: impute with median (robust gegen Ausreißer) 
    for col in num_cols:
        n = int(df[col].isna().sum())
        if n:
            df[col] = df[col].fillna(df[col].median())
            log.append(f"{n} fehlende Werte in '{col}' mit dem Median ersetzt")

    # 5) Categorical columns: impute with mode per column 
    for col in cat_cols:
        n = int(df[col].isna().sum())
        if n:
            mode = df[col].mode(dropna=True)
            if not mode.empty:
                df[col] = df[col].fillna(mode.iloc[0])
                log.append(f"{n} fehlende Werte in '{col}' mit dem häufigsten Wert ('{mode.iloc[0]}') ersetzt")
            else:
                # Fallback, wenn keine Mode bestimmbar ist
                df[col] = df[col].fillna("Unknown")
                log.append(f"{n} fehlende Werte in '{col}' mit 'Unknown' ersetzt")
            issues.append(f"Fehlende Werte in Spalte '{col}' mit dem häufigsten Wert bzw. 'Unknown' ersetzt.")
    
    _write(df, processed_data, sep)
    return {
        "quality_result": True,
        "quality": "high",
        "issues": issues or ["Fehlende Werte wurden erfolgreich ersetzt."],
        "processed_data": processed_data,
        "performed_action": log,
    }


@tool
def fix_outliers(processed_data: str, columns: list[str] | None = None) -> dict:
    """
    Marks implausible outliers (|z| > 3) in the given numeric columns as missing.
    Never deletes rows and never clips values.
    Args:
        processed_data: path of the csv file
        columns: numeric columns to treat (nothing is changed if omitted)

    Returns:
        dict with "performed_action": list of log lines
    """
    df, sep = read_csv_with_sep(processed_data)
    log: list[str] = []
    for col in columns or []:
        if col not in df.columns or not pd.api.types.is_numeric_dtype(df[col]):
            continue
        if is_protected_column(col, df[col]):
            continue  # zweite Absicherung: ID-, Ziel-/Flag- und Datumsspalten nie verändern
        mask = zscore_outlier_mask(df[col])
        n = int(mask.sum())
        if n:
            df[col] = df[col].astype("float64").mask(mask)
            if (df[col].dropna() % 1 == 0).all():
                df[col] = df[col].astype("Int64")
            log.append(f"{n} unplausible Werte in '{col}' als fehlend markiert")
    if log:
        _write(df, processed_data, sep)
    return {"performed_action": log}
