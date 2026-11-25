"""Erzeugt den fiktiven Demo-Datensatz ``data/demo_kunden.csv``.

Die Daten sind vollständig synthetisch (keine Namen, E-Mails, Telefonnummern,
IBANs). In den Datensatz werden Qualitätsfehler in exakt bekannter Anzahl
eingebaut, damit spätere Tests gegen feste Zahlen prüfen können.
"""

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

STICHTAG = date(2026, 10, 31)

SPALTEN = [
    "kunden_id", "alter", "kundensegment", "bundesland", "einlagen_eur",
    "anzahl_produkte", "umsatz_monat_eur", "kunde_seit", "letzte_aktivitaet",
    "gekuendigt",
]
BUNDESLAENDER = [
    "Baden-Württemberg", "Bayern", "Hessen", "Niedersachsen",
    "Nordrhein-Westfalen", "Sachsen",
]
SEGMENTE = ["Basis", "Standard", "Premium"]

N_FEHLT_EINLAGEN = 25
N_FEHLT_AKTIVITAET = 10
N_FEHLT_GEKUENDIGT = 6
N_KLEIN = 15
N_LEERZEICHEN = 5
N_ALTER_230 = 2
N_EXTREM_EINLAGE = 3
N_DUPLIKATE = 8


def _sauber(n: int, rng: np.random.Generator) -> pd.DataFrame:
    segment = rng.choice(SEGMENTE, size=n, p=[0.45, 0.40, 0.15])
    faktor = pd.Series(segment).map({"Basis": 1.0, "Standard": 2.5, "Premium": 6.0}).to_numpy()

    alter = np.clip(rng.normal(46, 15, n).round(), 18, 90).astype(int)
    einlagen = np.round(rng.lognormal(8.0, 0.9, n) * faktor, 2)
    produkte = np.clip(rng.poisson(1.2 * faktor ** 0.5, n) + 1, 1, 8).astype(int)
    umsatz = np.round(rng.gamma(2.0, 25.0, n) * faktor ** 0.5 * (0.6 + 0.2 * produkte), 2)

    stichtag = pd.Timestamp(STICHTAG)
    tage_aktiv = rng.integers(0, 720, n)  # Tage seit letzter Aktivität
    letzte = stichtag - pd.to_timedelta(tage_aktiv, unit="D")
    kunde_seit = letzte - pd.to_timedelta(rng.integers(30, 3650, n), unit="D")

    # Kündigung: mehr bei wenigen Produkten und lange zurückliegender Aktivität
    z = -2.6 + 0.0035 * tage_aktiv - 0.45 * (produkte - 2)
    gekuendigt = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)

    return pd.DataFrame({
        "kunden_id": np.arange(10001, 10001 + n),
        "alter": alter,
        "kundensegment": segment,
        "bundesland": rng.choice(BUNDESLAENDER, size=n),
        "einlagen_eur": einlagen,
        "anzahl_produkte": produkte,
        "umsatz_monat_eur": umsatz,
        "kunde_seit": kunde_seit.strftime("%Y-%m-%d"),
        "letzte_aktivitaet": letzte.strftime("%Y-%m-%d"),
        "gekuendigt": pd.array(gekuendigt, dtype="Int64"),
    })[SPALTEN]


def generate(n: int = 500, seed: int = 42) -> pd.DataFrame:
    """Erzeugt ``n`` Kunden plus 8 Duplikate, mit exakt gezählten Fehlern."""
    rng = np.random.default_rng(seed)
    df = _sauber(n, rng)

    # Disjunkte Zeilen für jeden Fehlertyp
    gruppen = {
        "einlagen_fehlt": N_FEHLT_EINLAGEN,
        "aktivitaet_fehlt": N_FEHLT_AKTIVITAET,
        "gekuendigt_fehlt": N_FEHLT_GEKUENDIGT,
        "alter_230": N_ALTER_230,
        "extrem": N_EXTREM_EINLAGE,
    }
    frei = list(rng.permutation(n))
    zeilen = {}
    for name, anzahl in gruppen.items():
        zeilen[name], frei = frei[:anzahl], frei[anzahl:]

    # Kategorienfehler: Kleinschreibung nur bei Standard/Premium, Leerzeichen nur bei Basis
    seg = df["kundensegment"]
    kandidaten_klein = [i for i in frei if seg.iat[i] in ("Standard", "Premium")]
    zeilen["klein"] = kandidaten_klein[:N_KLEIN]
    frei = [i for i in frei if i not in set(zeilen["klein"])]
    kandidaten_basis = [i for i in frei if seg.iat[i] == "Basis"]
    zeilen["leerzeichen"] = kandidaten_basis[:N_LEERZEICHEN]
    frei = [i for i in frei if i not in set(zeilen["leerzeichen"])]

    df["einlagen_eur"] = df["einlagen_eur"].astype(float)
    df.loc[zeilen["einlagen_fehlt"], "einlagen_eur"] = np.nan
    df.loc[zeilen["aktivitaet_fehlt"], "letzte_aktivitaet"] = None
    df.loc[zeilen["gekuendigt_fehlt"], "gekuendigt"] = pd.NA
    df.loc[zeilen["alter_230"], "alter"] = 230
    df.loc[zeilen["extrem"], "einlagen_eur"] = 2_500_000.0
    df.loc[zeilen["klein"], "kundensegment"] = df.loc[zeilen["klein"], "kundensegment"].str.lower()
    df.loc[zeilen["leerzeichen"], "kundensegment"] = "Basis "

    # Duplikate nur aus fehlerfreien Zeilen (damit Fehlerzahlen nach Dedup gleich bleiben)
    duplikate = rng.choice(frei, size=N_DUPLIKATE, replace=False)
    return pd.concat([df, df.iloc[duplikate]], ignore_index=True)


def csv_text(df: pd.DataFrame) -> str:
    """CSV-Text des Datensatzes (Semikolon, ohne Index, LF-Zeilenenden)."""
    return df.to_csv(sep=";", index=False, lineterminator="\n")


def main() -> None:
    ziel = Path(__file__).resolve().parent.parent / "data" / "demo_kunden.csv"
    ziel.parent.mkdir(parents=True, exist_ok=True)
    df = generate()
    ziel.write_bytes(csv_text(df).encode("utf-8"))
    print(f"{len(df)} Zeilen nach {ziel.name} geschrieben.")


if __name__ == "__main__":
    main()
