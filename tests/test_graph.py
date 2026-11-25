from pathlib import Path

import pandas as pd

DEMO = str(Path(__file__).resolve().parent.parent / "data" / "demo_kunden.csv")


def _nodes(path):
    from backend.main import app
    from backend.state import DataReportState

    order = []
    for update in app.stream(DataReportState(raw_data=path), stream_mode="updates"):
        order.extend(update.keys())
    return order


def test_pfad_high(fake_llm, tmp_output, tmp_path):
    fake_llm([], default="")
    p = tmp_path / "sauber.csv"
    pd.DataFrame({
        "kunden_id": range(1, 31),
        "alter": range(20, 50),
        "umsatz_monat_eur": [10.0 + i for i in range(30)],
    }).to_csv(p, sep=";", index=False)
    assert _nodes(str(p)) == ["Check", "kpi", "analysis", "report"]


def test_pfad_low(fake_llm, tmp_output):
    fake_llm([], default="")
    assert _nodes(DEMO) == ["Check", "preprocess", "kpi", "analysis", "report"]
