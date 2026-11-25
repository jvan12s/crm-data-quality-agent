"""Tests für den Demo-Daten-Generator (exakte Fehlerzahlen)."""

from datetime import date
from pathlib import Path

import pandas as pd

from scripts.generate_demo_data import STICHTAG, csv_text, generate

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


def test_eingecheckte_csv_entspricht_generator():
    pfad = Path(__file__).resolve().parent.parent / "data" / "demo_kunden.csv"
    assert pfad.read_bytes().decode("utf-8") == csv_text(generate())


def test_datumsregeln_und_churnrate():
    df = generate()
    seit = df["kunde_seit"].dropna()
    aktiv = df["letzte_aktivitaet"].dropna()
    for spalte in (seit, aktiv):
        assert spalte.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    assert (pd.to_datetime(aktiv).dt.date <= STICHTAG).all()
    beide = df.dropna(subset=["kunde_seit", "letzte_aktivitaet"])
    assert (beide["kunde_seit"] < beide["letzte_aktivitaet"]).all()
    quote = df["gekuendigt"].dropna().astype(int).mean()
    assert 0.10 <= quote <= 0.25
    assert isinstance(STICHTAG, date)
