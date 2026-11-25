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
                                   issues=["Dropped columns with > 60% missing values"]) == []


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
