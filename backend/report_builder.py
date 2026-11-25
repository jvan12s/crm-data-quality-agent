"""Report-Aufbau und Zahlenprüfung (deterministisch, kein LLM).

Der Report besteht aus der KI-Zusammenfassung und festen Abschnitten, die direkt
aus den berechneten Werten erzeugt werden. Jede Zahl der KI-Zusammenfassung, die
sich nicht auf berechnete Werte, Befunde oder Bereinigungsschritte zurückführen
lässt, wird mit " ⚠" markiert und am Ende aufgelistet. Der Text selbst wird
nicht verändert.
"""
import re

MARK = " ⚠"

# Datumsangaben (ISO und deutsch) werden wie Jahreszahlen nicht geprüft.
_DATE = re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}\.\d{1,2}\.\d{2,4}\b")

# Reihenfolge der Alternativen: eindeutige Tausenderformate vor einfachen Dezimalzahlen.
_NUMBER = re.compile(
    r"(?<!\w)(?<!\d[.,])"
    r"(?P<num>"
    r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?![\d])(?:[.,]\d+)?"  # 50 000 (Leerzeichen als Tausendertrenner)
    r"|\d{1,3}(?:\.\d{3})+,\d+"      # 1.234,5   (deutsch)
    r"|\d{1,3}(?:,\d{3})+\.\d+"     # 1,234.5   (englisch)
    r"|\d{1,3}(?:\.\d{3}){2,}"      # 1.234.567 (deutsch)
    r"|\d{1,3}(?:,\d{3}){2,}"       # 1,234,567 (englisch)
    r"|\d+(?:[.,]\d+)?"             # 1234, 12,5, 0.42, 1.234 (mehrdeutig)
    r")"
    r"(?P<suf>[ \u00a0\u202f]?(?:Tsd\.?|Mio\.?|k)(?![A-Za-z]))?"  # 26.9k, 26,9 Tsd., 1,2 Mio.
    r"(?P<pct>\s?%)?"
)


_SUFFIX_FACTOR = {"k": 1_000, "tsd": 1_000, "mio": 1_000_000}


def _values(num: str) -> tuple[float, list[float]]:
    """Hauptwert und alternative Lesarten einer Zahl in deutscher oder englischer Schreibweise."""
    if "," in num and "." in num:
        if num.rfind(",") > num.rfind("."):
            return float(num.replace(".", "").replace(",", ".")), []
        return float(num.replace(",", "")), []
    sep = "," if "," in num else "." if "." in num else None
    if sep is None:
        return float(num), []
    groups = num.split(sep)
    if len(groups) > 2:  # nur als Tausendertrennung sinnvoll
        return float(num.replace(sep, "")), []
    as_decimal = float(num.replace(",", "."))
    if len(groups[1]) == 3 and groups[0] != "0":  # z. B. 1.234 oder 12,500: beide Lesarten
        as_thousands = float(num.replace(sep, ""))
        return (as_thousands, [as_decimal]) if sep == "." else (as_decimal, [as_thousands])
    return as_decimal, []


def _decimals(num: str, value: float) -> int:
    """Nachkommastellen der Schreibweise (0 bei Tausendertrennung ohne Dezimalteil)."""
    if float(re.sub(r"[.,]", "", num)) == value:
        return 0
    return len(re.split(r"[.,]", num)[-1])


def _scan(text: str) -> list[dict]:
    if not text:
        return []
    dates = [m.span() for m in _DATE.finditer(text)]
    found = []
    for m in _NUMBER.finditer(text):
        start, end = m.span()
        if any(s <= start < e for s, e in dates):
            continue
        num = re.sub(r"[ \u00a0\u202f]", "", m.group("num"))
        factor = _SUFFIX_FACTOR[m.group("suf").strip().rstrip(".").lower()] if m.group("suf") else 1
        value, alternatives = _values(num)
        found.append({"start": start, "end": end, "raw": re.sub(r"[\u00a0\u202f]", " ", m.group(0)),
                      "num": num, "factor": factor, "base": value, "base_alternatives": alternatives,
                      "value": value * factor, "alternatives": [a * factor for a in alternatives]})
    return found


def extract_numbers(text: str) -> list[tuple[str, float]]:
    """Alle Zahlen eines Textes als (Originaltext, Wert); ein folgendes `%` gehört zum Originaltext."""
    return [(n["raw"], n["value"]) for n in _scan(text)]


def _collect(obj, out: list[float]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        for n in _scan(obj):
            out.append(n["value"])
            out.extend(n["alternatives"])
    elif isinstance(obj, dict):
        for key, value in obj.items():
            _collect(str(key), out)
            _collect(value, out)
    elif isinstance(obj, (list, tuple, set)):
        for item in obj:
            _collect(item, out)


def _percent_numbers(texts) -> list[float]:
    """Zahlen, die in den Texten selbst mit `%` stehen (z. B. „mehr als 70% fehlende Werte“)."""
    out: list[float] = []
    for text in texts:
        for n in _scan(text if isinstance(text, str) else ""):
            if "%" in n["raw"]:
                out.append(n["value"])
                out.extend(n["alternatives"])
    return out


def _sources(kpi_results, performed_action, issues) -> tuple[list[float], list[float], list[float]]:
    """Belegte Zahlen: (KPI-Werte, alle übrigen Zahlen aus kpi_results, Bereinigung und Befunden,
    Prozentangaben aus Bereinigung und Befunden)."""
    kpi_results = kpi_results or {}
    kpi_values: list[float] = []
    rest_of_kpis = []
    for k in kpi_results.get("kpis") or []:
        if isinstance(k, dict):
            _collect(k.get("wert"), kpi_values)
            rest_of_kpis.append({key: value for key, value in k.items() if key != "wert"})
        else:
            rest_of_kpis.append(k)
    other: list[float] = []
    _collect({key: value for key, value in kpi_results.items() if key != "kpis"}, other)
    _collect(rest_of_kpis, other)
    _collect(list(performed_action or []), other)
    _collect(list(issues or []), other)
    return kpi_values, other, _percent_numbers(list(performed_action or []) + list(issues or []))


def _variants(value: float, percent_in_text: bool) -> list[float]:
    """×100 nur für Anteile (|x| ≤ 1), ÷100 nur, wenn die Zahl im Text kein `%` trägt."""
    out = [value]
    if abs(value) <= 1:
        out.append(value * 100)
    if not percent_in_text:
        out.append(value / 100)
    return out


def _ignored(n: dict) -> bool:
    """Kleine ganze Zahlen (0–10) und Jahreszahlen bleiben ungeprüft – außer mit `%` (z. B. „5 %“)."""
    if "%" in n["raw"]:
        return False
    value = n["value"]
    if value != int(value) or n["num"] != str(int(value)):
        return False
    return 0 <= value <= 10 or 1900 <= value <= 2100


def _tolerance(base: float, decimals: int, factor: int) -> float:
    """Halbe gezeigte Genauigkeit: Nachkommastellen (mit Mengenfaktor) bzw. Endnullen großer ganzer Zahlen.
    Die Endnullen-Toleranz beträgt höchstens 10 % des Textwerts (30.000 belegt nicht 26.896,89)."""
    tol = 0.5 * 10 ** -decimals * factor
    if factor == 1 and base == int(base) and abs(base) >= 1000:
        digits = str(int(abs(base)))
        zeros = len(digits) - len(digits.rstrip("0"))
        if zeros >= 1:
            tol = max(tol, min(0.5 * 10 ** zeros, 0.1 * abs(base)))
    return tol


def _rounds_to(value: float, tol: float, allowed: float, truncatable: bool = False) -> bool:
    """Der Text zeigt `allowed`, gerundet auf die gezeigte Genauigkeit (Toleranz `tol`).
    `truncatable`: ganze Zahl ab 1000 ohne Nachkommastellen, auch abgeschnitten (23.417 für 23.417,51)."""
    diff = abs(abs(value) - abs(allowed))
    return diff <= tol + 1e-9 or (truncatable and diff < 1)


def _verified(value: float, tol: float, percent_in_text: bool, kpi_values, other, percent_given,
              truncatable: bool = False) -> bool:
    for k in kpi_values:
        for a in _variants(k, percent_in_text):
            if abs(abs(value) - abs(a)) <= 0.01 * abs(a) or _rounds_to(value, tol, a, truncatable):
                return True
    if percent_in_text:
        # Prozentangaben nur gegen Anteile × 100 und Zahlen, die in Befunden/Bereinigung mit % stehen –
        # nicht gegen Zählungen, Alter oder Mittelwerte
        allowed = [o * 100 for o in other if abs(o) <= 1] + list(percent_given)
    else:
        allowed = [a for o in other for a in _variants(o, percent_in_text)]
    return any(_rounds_to(value, tol, a, truncatable) for a in allowed)


def _truncatable(n: dict, base: float) -> bool:
    """Ganze Zahl ab 1000, ohne Nachkommastellen und ohne Mengenfaktor geschrieben."""
    return n["factor"] == 1 and _decimals(n["num"], base) == 0 and abs(base) >= 1000


def _unverified(text, kpi_results, performed_action, issues) -> list[dict]:
    kpi_values, other, percent_given = _sources(kpi_results, performed_action, issues)
    out = []
    for n in _scan(text):
        if _ignored(n):
            continue
        percent = "%" in n["raw"]
        candidates = list(zip([n["base"]] + n["base_alternatives"], [n["value"]] + n["alternatives"]))
        if not any(_verified(v, _tolerance(b, _decimals(n["num"], b), n["factor"]), percent, kpi_values, other,
                             percent_given, _truncatable(n, b))
                   for b, v in candidates):
            out.append(n)
    return out


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def find_unverified_numbers(text: str, kpi_results: dict, performed_action: list[str],
                            issues: list[str] | None = None) -> list[str]:
    """Zahlen im Text, die sich nicht auf berechnete Werte, Bereinigung oder Befunde zurückführen lassen."""
    return _unique([n["raw"] for n in _unverified(text, kpi_results, performed_action, issues)])


def _mark(text: str, unverified: list[dict]) -> str:
    for n in sorted(unverified, key=lambda n: n["start"], reverse=True):
        text = text[: n["end"]] + MARK + text[n["end"]:]
    return text


def _demote_headings(text: str) -> str:
    """`#`/`##` der KI-Zusammenfassung werden zu `###`, damit die Gliederung des Reports bleibt."""
    return re.sub(r"(?m)^#{1,2}(?=\s)", "###", text)


def _fmt(value) -> str:
    if value is None:
        return "–"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{int(value):,}".replace(",", ".")


def _cell(value) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def _bullets(items: list[str], empty: str) -> list[str]:
    return [f"- {item}" for item in items] if items else [empty]


def build_report(analysis_text: str, kpi_results: dict, issues: list[str],
                 performed_action: list[str], llm_warnings: list[str] | None = None) -> tuple[str, list[str]]:
    """Markdown-Report um die KI-Zusammenfassung; zweites Element = nicht belegte Zahlen."""
    kpi_results = kpi_results or {}
    issues, performed_action = list(issues or []), list(performed_action or [])
    text = (analysis_text or "").strip()
    unverified = _unverified(text, kpi_results, performed_action, issues)
    unverified_raw = _unique([n["raw"] for n in unverified])

    lines = ["# Datenqualitäts- und KPI-Report", ""]

    lines += ["## Zusammenfassung (KI-generiert)", ""]
    lines.append(_demote_headings(_mark(text, unverified)) if text else "_Keine KI-Zusammenfassung vorhanden._")
    lines.append("")

    kpis = kpi_results.get("kpis") or []
    computable = [k for k in kpis if k.get("berechenbar")]
    lines += ["## Berechnete Kennzahlen", ""]
    basis = kpi_results.get("basis") or {}
    if basis:
        lines += [f"Datenbasis: {_fmt(basis.get('zeilen'))} Zeilen, {_fmt(basis.get('spalten'))} Spalten.", ""]
    if computable:
        lines += ["| KPI | Wert | Einheit | Basis n | Formel |", "|---|---|---|---|---|"]
        for k in computable:
            lines.append(f"| {_cell(k.get('name'))} | {_fmt(k.get('wert'))} | {_cell(k.get('einheit'))} "
                         f"| {_fmt(k.get('basis_n'))} | {_cell(k.get('formel'))} |")
    else:
        lines.append("_Keine KPI berechenbar._")
    lines.append("")

    not_computable = [k for k in kpis if not k.get("berechenbar")]
    if not_computable:
        lines += ["## Nicht berechenbare KPIs", ""]
        lines += [f"- **{k.get('name')}**: {k.get('grund') or 'kein Grund angegeben'}" for k in not_computable]
        lines.append("")

    lines += ["## Datenqualität: Befunde", ""] + _bullets(issues, "_Keine Befunde._") + [""]
    lines += ["## Durchgeführte Bereinigung", ""]
    lines += _bullets(performed_action, "_Keine Bereinigung durchgeführt._") + [""]

    if llm_warnings:
        lines += ["## Hinweise zur KI-Verarbeitung", ""] + _bullets(_unique(llm_warnings), "") + [""]

    if unverified_raw:
        lines += ["## Nicht verifizierte Angaben", "",
                  "Diese Zahlen aus der KI-Zusammenfassung lassen sich nicht auf berechnete Werte, "
                  "Befunde oder Bereinigungsschritte zurückführen (im Text mit ⚠ markiert):", ""]
        lines += [f"- {raw}" for raw in unverified_raw]
        lines.append("")

    return "\n".join(lines).rstrip() + "\n", unverified_raw
