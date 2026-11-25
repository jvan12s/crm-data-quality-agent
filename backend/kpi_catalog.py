"""Katalog der Standard-CRM-Kennzahlen (Namen, Aliase, Einheit, Formel).

Die Berechnung selbst steht in backend/agents/kpi_agent.py; hier steht nur,
welche Kennzahlen es gibt und wie man eine Nutzeranfrage einer Kennzahl zuordnet.
"""
from dataclasses import dataclass, field


@dataclass
class KpiDefinition:
    name: str
    aliases: list[str] = field(default_factory=list)
    einheit: str = ""
    formel: str = ""


KPI_CATALOG: list[KpiDefinition] = [
    KpiDefinition(
        name="Churn Rate",
        aliases=["churn rate", "customer churn rate", "kündigungsquote", "kuendigungsquote",
                 "abwanderungsquote", "churn"],
        einheit="%",
        formel="Mittelwert der vorhandenen Kündigungs-Flags (0/1) × 100; fehlende Flags zählen nicht mit",
    ),
    KpiDefinition(
        name="ARPU",
        aliases=["arpu", "average revenue per user", "umsatz pro kunde"],
        einheit="EUR/Monat",
        formel="Mittelwert des Monatsumsatzes über alle Kunden mit Umsatzwert",
    ),
    KpiDefinition(
        name="CLV",
        aliases=["clv", "customer lifetime value", "kundenwert"],
        einheit="EUR",
        formel=("Mittelwert aus Monatsumsatz × Monate seit Kundenbeginn bis Stichtag "
                "(bisheriger Kundenwert, keine Prognose); Monate = Tage / 30.4375; "
                "numerische Laufzeit-Spalte wird direkt als Monate interpretiert"),
    ),
    KpiDefinition(
        name="Aktive-Kunden-Quote",
        aliases=["aktive kunden", "aktive-kunden-quote", "active customer rate", "aktivitätsquote",
                 "aktivitaetsquote"],
        einheit="%",
        formel="Anteil der Kunden mit letzter Aktivität höchstens 90 Tage vor dem Stichtag × 100; "
               "Stichtag = späteste Aktivität in den Daten",
    ),
    KpiDefinition(
        name="Produkte pro Kunde",
        aliases=["produkte pro kunde", "products per customer"],
        einheit="Stück",
        formel="Mittelwert der Produktanzahl über alle Kunden mit Wert",
    ),
    KpiDefinition(
        name="Durchschnittsalter",
        aliases=["durchschnittsalter", "average age", "age", "alter"],
        einheit="Jahre",
        formel="Mittelwert der Altersspalte",
    ),
]


def _contains_words(text: str, phrase: str) -> bool:
    """True, wenn phrase als ganze Wortfolge in text vorkommt."""
    return f" {phrase} " in f" {text} "


def match_kpi(requested: str) -> KpiDefinition | None:
    """Ordnet eine Anfrage einer Katalog-KPI zu.

    1. Gleichheit mit Name oder Alias (casefold/strip).
    2. Sonst (nur bei mindestens 4 Zeichen) ein Alias als ganze Wortfolge in der Anfrage
       oder eine mehrwortige Anfrage als ganze Wortfolge in einem Alias.
       Einzelne Wörter wie "user" oder "kunde" treffen so keine KPI.
    """
    q = " ".join(str(requested).strip().casefold().split())
    if not q:
        return None
    for kpi in KPI_CATALOG:
        if q in [kpi.name.casefold()] + [a.casefold() for a in kpi.aliases]:
            return kpi
    if len(q) < 4:
        return None
    for kpi in KPI_CATALOG:
        for a in (x.casefold() for x in kpi.aliases):
            if len(a) >= 4 and _contains_words(q, a):
                return kpi
            if " " in q and _contains_words(a, q):
                return kpi
    return None
