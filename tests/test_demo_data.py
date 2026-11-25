"""Tests für den Demo-Daten-Generator (exakte Fehlerzahlen)."""

from scripts.generate_demo_data import generate

SPALTEN = [
    "kunden_id", "alter", "kundensegment", "bundesland", "einlagen_eur",
    "anzahl_produkte", "umsatz_monat_eur", "kunde_seit", "letzte_aktivitaet",
    "gekuendigt",
]


def test_form():
    df = generate()
    assert df.shape == (508, 10)
    assert list(df.columns) == SPALTEN


def test_fehler_exakt():
    df = generate()
    assert df.duplicated().sum() == 8
    assert df["einlagen_eur"].isna().sum() == 25
    assert df["letzte_aktivitaet"].isna().sum() == 10
    assert df["gekuendigt"].isna().sum() == 6
    assert (df["alter"] == 230).sum() == 2
    assert (df["einlagen_eur"] == 2_500_000).sum() == 3
    assert (~df["kundensegment"].isin(["Basis", "Standard", "Premium"])).sum() == 20


def test_fehler_nach_duplikatentfernung_unveraendert():
    df = generate().drop_duplicates()
    assert len(df) == 500
    assert df["einlagen_eur"].isna().sum() == 25
    assert df["letzte_aktivitaet"].isna().sum() == 10
    assert df["gekuendigt"].isna().sum() == 6
    assert (df["alter"] == 230).sum() == 2


def test_reproduzierbar():
    assert generate(seed=1).equals(generate(seed=1))


def test_keine_personendaten():
    df = generate()
    assert not {"name", "email", "telefon", "iban"} & set(df.columns)
