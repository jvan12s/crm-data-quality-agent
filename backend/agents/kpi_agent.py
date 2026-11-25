"""KPI-Knoten: berechnet alle Zahlen des Reports deterministisch mit pandas (kein LLM)."""
import re

import pandas as pd

from backend.helper import is_protected_column, parse_dates, read_csv_auto
from backend.kpi_catalog import KPI_CATALOG, KpiDefinition, match_kpi
from backend.state import DataReportState

DAYS_PER_MONTH = 30.4375
ACTIVE_DAYS = 90
MAX_CATEGORIES = 15

PAT_FLAG = r"(churn|gekuendigt|gekündigt|kuendigung|kündigung)"
PAT_REVENUE = r"(umsatz|revenue|erloes|erlös)"
PAT_START = r"(kunde_seit|tenure|laufzeit|vertragsbeginn)"
PAT_ACTIVITY = r"(letzte_aktivitaet|last_transaction|letzte_transaktion|last_activity)"
PAT_PRODUCTS = r"(anzahl_produkte|product_count|produkte)"
PAT_AGE = r"^(alter|age)$"


def _r(value, digits=2):
    """Plain-Python-Float, gerundet; NaN/None -> None."""
    if value is None or pd.isna(value):
        return None
    return round(float(value), digits)


def _find(df: pd.DataFrame, pattern: str, prefer: str | None = None, numeric: bool = True) -> str | None:
    """Erste passende Spalte. Bei mehreren Treffern zuerst numerische Spalten (numeric=True; nicht bei
    Datumsspalten), darunter zuerst solche, deren Name `prefer` enthält (z. B. "monat" für ARPU/CLV)."""
    matches = [col for col in df.columns if re.search(pattern, str(col).casefold())]
    if numeric:
        matches = [col for col in matches if _is_numeric(df[col])] or matches
    if prefer:
        matches = [col for col in matches if prefer in str(col).casefold()] or matches
    return matches[0] if matches else None


def _num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _dates(series: pd.Series) -> pd.Series:
    return parse_dates(series)  # deutsche und ISO-Daten mit festem Format


def _result(d: KpiDefinition, wert=None, basis_n=None, grund=None) -> dict:
    ok = wert is not None
    return {
        "name": d.name,
        "wert": _r(wert) if ok else None,
        "einheit": d.einheit,
        "basis_n": int(basis_n) if ok and basis_n is not None else None,
        "berechenbar": ok,
        "grund": None if ok else grund,
        "formel": d.formel,
    }


def _missing(d: KpiDefinition, *patterns: str) -> dict:
    return _result(d, grund="keine passende Spalte gefunden (erwartet: Spaltenname passend zu "
                            + " und ".join(patterns) + ")")


def _no_values(d: KpiDefinition) -> dict:
    return _result(d, grund="keine gültigen Werte in der passenden Spalte")


def _mean_kpi(d: KpiDefinition, df: pd.DataFrame, pattern: str, prefer: str | None = None) -> dict:
    col = _find(df, pattern, prefer)
    if col is None:
        return _missing(d, pattern)
    values = _num(df[col]).dropna()
    if values.empty:
        return _no_values(d)
    return _result(d, values.mean(), len(values))


def _churn(d: KpiDefinition, df: pd.DataFrame) -> dict:
    col = _find(df, PAT_FLAG)
    if col is None:
        return _missing(d, PAT_FLAG)
    flags = _num(df[col])
    flags = flags[flags.isin([0, 1])]
    if flags.empty:
        return _no_values(d)
    return _result(d, flags.mean() * 100, len(flags))


def _is_numeric(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def _start_dates(series: pd.Series) -> pd.Series | None:
    """Datumswerte der Beginn-Spalte; None, wenn die Spalte Monate (Zahlen) enthält.

    Ganze Zahlen im Bereich 19000101-21001231 gelten als Datum im Format YYYYMMDD.
    """
    if not _is_numeric(series):
        return _dates(series)
    values = series.dropna()
    if len(values) and values.between(19000101, 21001231).all() and (values % 1 == 0).all():
        return pd.to_datetime(series.astype("Int64").astype("string"), format="%Y%m%d", errors="coerce")
    return None


def _stichtag(df: pd.DataFrame):
    """R-PF3: Maximum der Aktivitätsspalte, sonst Maximum der Kundenbeginn-Spalte."""
    col = _find(df, PAT_ACTIVITY, numeric=False)
    if col is not None:
        mx = _dates(df[col]).max()
        if not pd.isna(mx):
            return mx
    col = _find(df, PAT_START, numeric=False)
    if col is not None:
        parsed = _start_dates(df[col])
        if parsed is not None and not pd.isna(parsed.max()):
            return parsed.max()
    return None


def _clv(d: KpiDefinition, df: pd.DataFrame) -> dict:
    rev, start = _find(df, PAT_REVENUE, "monat"), _find(df, PAT_START, numeric=False)
    if rev is None or start is None:
        return _missing(d, PAT_REVENUE, PAT_START)
    parsed = _start_dates(df[start])
    if parsed is None:
        months = _num(df[start])  # Laufzeit direkt in Monaten
    else:
        if parsed.notna().sum() == 0:
            return _result(d, grund="Spalte für Kundenbeginn ist weder Datum noch Zahl (Monate)")
        stichtag = _stichtag(df)
        if stichtag is None:
            return _no_values(d)
        months = (stichtag - parsed).dt.days / DAYS_PER_MONTH
    clv = (_num(df[rev]) * months)[months >= 0].dropna()
    if clv.empty:
        return _no_values(d)
    return _result(d, clv.mean(), len(clv))


def _activity_days(df: pd.DataFrame, col: str):
    dates = _dates(df[col]).dropna()
    if dates.empty:
        return None, None
    stichtag = dates.max()
    return stichtag, (stichtag - dates).dt.days


def _active_rate(d: KpiDefinition, df: pd.DataFrame) -> dict:
    col = _find(df, PAT_ACTIVITY, numeric=False)
    if col is None:
        return _missing(d, PAT_ACTIVITY)
    _, days = _activity_days(df, col)
    if days is None:
        return _no_values(d)
    return _result(d, (days <= ACTIVE_DAYS).mean() * 100, len(days))


def _compute(d: KpiDefinition, df: pd.DataFrame) -> dict:
    if d.name == "Churn Rate":
        return _churn(d, df)
    if d.name == "ARPU":
        return _mean_kpi(d, df, PAT_REVENUE, "monat")
    if d.name == "CLV":
        return _clv(d, df)
    if d.name == "Aktive-Kunden-Quote":
        return _active_rate(d, df)
    if d.name == "Produkte pro Kunde":
        return _mean_kpi(d, df, PAT_PRODUCTS)
    if d.name == "Durchschnittsalter":
        return _mean_kpi(d, df, PAT_AGE)
    return _result(d, grund="KPI nicht im Katalog – nicht automatisch berechenbar")


def _numeric_stats(df: pd.DataFrame) -> dict:
    out = {}
    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col]):
            continue
        if is_protected_column(col, df[col]):
            continue
        s = df[col].dropna()
        if s.empty:
            continue
        out[str(col)] = {"n": int(len(s)), "mittelwert": _r(s.mean()), "median": _r(s.median()),
                         "min": _r(s.min()), "max": _r(s.max())}
    return out


def _categories(df: pd.DataFrame) -> dict:
    out = {}
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) or is_protected_column(col, s):
            continue
        s = s.dropna()
        if s.empty or s.nunique() > MAX_CATEGORIES:
            continue
        out[str(col)] = {str(k): int(v) for k, v in s.value_counts().items()}
    return out


def _per_category(df: pd.DataFrame, kategorien: dict, numerisch: dict) -> dict:
    """Kategorie -> Zahlenspalte -> Ausprägung -> {"mittelwert", "median"} (Median robust gegen Extremwerte)."""
    out = {}
    for cat in kategorien:
        per = {}
        for num in numerisch:
            stats = df.groupby(cat)[num].agg(["mean", "median"]).dropna(how="all")
            if not stats.empty:
                per[num] = {str(k): {"mittelwert": _r(row["mean"]), "median": _r(row["median"])}
                            for k, row in stats.iterrows()}
        if per:
            out[cat] = per
    return out


def _freshness(df: pd.DataFrame) -> dict:
    out = {}
    for col in df.columns:
        if not re.search(PAT_ACTIVITY, str(col).casefold()):
            continue
        stichtag, days = _activity_days(df, col)
        if days is None:
            continue
        out[str(col)] = {"stichtag": stichtag.strftime("%Y-%m-%d"),
                         "anteil_aktiv_90_tage": _r((days <= ACTIVE_DAYS).mean(), 4),
                         "median_tage_seit": _r(days.median())}
    return out


def compute_kpis(csv_path: str, requested: list[str]) -> dict:
    df = read_csv_auto(csv_path)
    numerisch = _numeric_stats(df)
    kategorien = _categories(df)

    if requested:
        defs, seen = [], set()
        for req in requested:
            d = match_kpi(req) or KpiDefinition(name=str(req).strip(), formel="")
            if d.name not in seen:
                seen.add(d.name)
                defs.append(d)
    else:
        defs = list(KPI_CATALOG)

    return {
        "basis": {"zeilen": int(len(df)), "spalten": int(len(df.columns))},
        "numerisch": numerisch,
        "kategorien": kategorien,
        "je_kategorie": _per_category(df, kategorien, numerisch),
        "aktualitaet": _freshness(df),
        "kpis": [_compute(d, df) for d in defs],
    }


def kpi(state: DataReportState) -> dict:
    """Graph-Knoten: rechnet die KPIs auf der bereinigten (sonst der Roh-)Datei."""
    return {"kpi_results": compute_kpis(state.processed_data or state.raw_data, state.kpi)}
