from backend.report_builder import build_report, extract_numbers, find_unverified_numbers


def _kpi_results(kpis=None, **extra):
    base = {"basis": {"zeilen": 508, "spalten": 10}, "numerisch": {}, "kategorien": {},
            "je_kategorie": {}, "aktualitaet": {}, "kpis": kpis or []}
    base.update(extra)
    return base


def _kpi(name, wert, einheit="%", basis_n=500, formel="f"):
    ok = wert is not None
    return {"name": name, "wert": wert, "einheit": einheit, "basis_n": basis_n if ok else None,
            "berechenbar": ok, "grund": None if ok else "keine passende Spalte gefunden", "formel": formel}


def test_extract_formate():
    found = extract_numbers("Churn 12,5 % bei 1.234,5 EUR und Anteil 0.42.")
    assert [v for _, v in found] == [12.5, 1234.5, 0.42]
    assert found[0][0] == "12,5 %"


def test_extract_englisch_und_bezeichner():
    found = extract_numbers("Summe 1,234.5 in top3 und kpi_90 sowie 31.10.2026, 2026-10-31.")
    assert [v for _, v in found] == [1234.5]


def test_beleg_aus_kpi():
    kr = _kpi_results([_kpi("Churn Rate", 12.47)])
    assert find_unverified_numbers("Die Churn Rate liegt bei 12,5 %.", kr, []) == []


def test_prozent_anteil():
    kr = _kpi_results(aktualitaet={"letzte_aktivitaet": {"anteil_aktiv_90_tage": 0.31}})
    assert find_unverified_numbers("31 % der Kunden sind aktiv.", kr, []) == []


def test_beleg_aus_bereinigung_und_befunden():
    kr = _kpi_results()
    text = "Es wurden 37 Duplikate entfernt, 60 % Grenze."
    assert find_unverified_numbers(text, kr, ["37 exakte Duplikate entfernt"],
                                   issues=["Spalten mit mehr als 60% fehlenden Werten entfernt: x"]) == []


def test_erfundene_zahl():
    kr = _kpi_results([_kpi("Churn Rate", 20.92)])
    text = "### Überblick\nDie Churn Rate liegt bei 20,92 %, aber 73 % der Premiumkunden sind aktiv."
    assert find_unverified_numbers(text, kr, []) == ["73 %"]
    report, unverified = build_report(text, kr, [], [])
    assert unverified == ["73 %"]
    assert "73 % ⚠" in report
    assert "20,92 % ⚠" not in report


def test_rundung_nicht_zu_grosszuegig():
    kr = _kpi_results([_kpi("Anteil", 0.31, einheit="")])
    assert find_unverified_numbers("Wert 0,5 und 0,3 und 0.31", kr, []) == ["0,5"]


def test_ignoriert_kleine_zahlen_und_jahre():
    kr = _kpi_results()
    assert find_unverified_numbers("Wir sehen 3 Segmente im Jahr 2026.", kr, []) == []


def test_abschnitte():
    kr = _kpi_results([_kpi("Churn Rate", 20.92), _kpi("NPS", None, einheit="")])
    report, _ = build_report("### Fazit\n73 % sind erfunden.", kr, ["Fehlende Werte in 'alter'"],
                             ["8 exakte Duplikate entfernt"])
    order = ["# Datenqualitäts- und KPI-Report", "## Zusammenfassung (KI-generiert)",
             "## Berechnete Kennzahlen", "## Nicht berechenbare KPIs", "## Datenqualität: Befunde",
             "## Durchgeführte Bereinigung", "## Nicht verifizierte Angaben"]
    positions = [report.index(h + "\n") for h in order]
    assert positions == sorted(positions)
    assert "| KPI | Wert | Einheit | Basis n | Formel |" in report
    assert "| Churn Rate | 20,92 | % | 500 | f |" in report

    leer, unverified = build_report("### Fazit\nAlles ruhig.", _kpi_results([_kpi("Churn Rate", 20.92)]), [], [])
    assert unverified == []
    assert "## Nicht berechenbare KPIs" not in leer
    assert "## Nicht verifizierte Angaben" not in leer
    assert "## Datenqualität: Befunde" in leer and "## Durchgeführte Bereinigung" in leer


def test_report_ohne_kpi_results():
    report, unverified = build_report("", None, [], [])
    assert "## Berechnete Kennzahlen" in report
    assert "## Zusammenfassung (KI-generiert)" in report
    assert unverified == []


def test_tabellen_und_ueberschriften_werden_geprueft():
    kr = _kpi_results([_kpi("ARPU", 87.27, einheit="EUR/Monat")])
    text = "### Umsatz 777 EUR\n| KPI | Wert |\n|---|---|\n| ARPU | 87,27 |\n| CLV | 4711 |"
    assert find_unverified_numbers(text, kr, []) == ["777", "4711"]


def _fixture():
    return _kpi_results(
        [_kpi("Churn Rate", 21.05), _kpi("CLV", 4708.4, einheit="EUR")],
        numerisch={"umsatz": {"n": 31, "mittelwert": 47.08, "median": 72.63}},
        aktualitaet={"letzte_aktivitaet": {"anteil_aktiv_90_tage": 0.1225}},
    )


def test_gerundeter_kpi_prozentwert_belegt():
    assert find_unverified_numbers("Die Churn Rate liegt bei 21 % (genau 21,1 %).", _fixture(), []) == []


def test_erfundener_prozentwert_auf_kleinem_fixture():
    assert find_unverified_numbers("38 % der Kunden sind Premium.", _fixture(), []) == ["38 %"]


def test_mal_100_nur_fuer_anteile():
    # 0.1225 ist ein Anteil -> 12,25 % belegt; 47.08 ist kein Anteil -> 4708 nicht über ×100 belegt
    kr = _kpi_results(numerisch={"umsatz": {"mittelwert": 47.08}},
                      aktualitaet={"a": {"anteil_aktiv_90_tage": 0.1225}})
    assert find_unverified_numbers("Aktiv: 12,25 %, Summe 4708.", kr, []) == ["4708"]


def test_durch_100_nicht_bei_prozentangabe():
    kr = _kpi_results(numerisch={"umsatz": {"n": 31}})
    assert find_unverified_numbers("Anteil 0,31 und 0,31 %", kr, []) == ["0,31 %"]


def test_relative_toleranz_nur_fuer_kpi_werte():
    nur_statistik = _kpi_results(numerisch={"umsatz": {"mittelwert": 4708.4}})
    assert find_unverified_numbers("Wert 4711 und 4708", nur_statistik, []) == ["4711"]
    als_kpi = _kpi_results([_kpi("CLV", 4708.4, einheit="EUR")])
    assert find_unverified_numbers("Wert 4711 und 4708", als_kpi, []) == []


def _mittel(wert):
    return _kpi_results(je_kategorie={"segment": {"Basis": {"einlagen_eur": {"mittelwert": wert}}}})


def test_rundung_auf_hunderter_und_zehner():
    kr = _mittel(26896.89)
    assert find_unverified_numbers("Basis liegt bei 26.900 €.", kr, []) == []
    assert find_unverified_numbers("Bayern liegt bei 8.830 €.", _mittel(8826.63), []) == []


def test_rundung_auf_tausender_grenzen():
    kr = _mittel(26896.89)
    assert find_unverified_numbers("Wert 27.000 €", kr, []) == []
    assert find_unverified_numbers("Wert 28.000 €", kr, []) == ["28.000"]
    assert find_unverified_numbers("Wert 26.950 €", kr, []) == ["26.950"]


def test_mengensuffixe():
    kr = _mittel(26896.89)
    assert find_unverified_numbers("Wert 26.9k € und 26,9 Tsd. €", kr, []) == []
    assert find_unverified_numbers("Wert 30k €", kr, []) == ["30k"]
    assert find_unverified_numbers("1,2 Mio. Euro", _mittel(1203000), []) == []
    text = "Wert 27k und 99 Tsd."
    report, unverified = build_report(text, _mittel(26896.89), [], [])
    assert unverified == ["99 Tsd."]
    assert "99 Tsd. ⚠" in report and "27k ⚠" not in report


def test_leerzeichen_als_tausendertrenner():
    assert [v for _, v in extract_numbers("Summe 50 000 und 12 345,5 EUR")] == [50000.0, 12345.5]
    assert [v for _, v in extract_numbers("Summe 50 000 und 7 000")] == [50000.0, 7000.0]
    assert find_unverified_numbers("Summe 50 000 €", _mittel(50012), []) == []
