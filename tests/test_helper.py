import pandas as pd

from backend.helper import read_csv_auto, select_outlier_columns


def test_read_csv_auto_bom_semikolon(tmp_path):
    p = tmp_path / "a.csv"
    p.write_bytes("﻿kunden_id;alter\n1;30\n2;40\n".encode("utf-8"))
    df = read_csv_auto(str(p))
    assert list(df.columns)[0] == "kunden_id"
    assert len(df) == 2


def test_read_csv_auto_cp1252(tmp_path):
    p = tmp_path / "b.csv"
    p.write_bytes("kunden_id;bundesland\n1;Baden-Württemberg\n2;Bayern\n".encode("cp1252"))
    df = read_csv_auto(str(p))
    assert df["bundesland"].iloc[0] == "Baden-Württemberg"


def _df():
    return pd.DataFrame({"kunden_id": [1, 2], "alter": [30, 40], "name": ["a", "b"]})


def test_select_outlier_columns_literal_eval(fake_llm, tmp_path, monkeypatch):
    llm = fake_llm([], default="__import__('os').system('x')")
    called = []
    import os
    monkeypatch.setattr(os, "system", lambda *a: called.append(a))
    # Fallback: alle numerischen, nicht geschützten Spalten (kunden_id ist geschützt)
    assert select_outlier_columns(llm, _df()) == ["alter"]
    assert called == []


def test_select_outlier_columns_liste(fake_llm):
    llm = fake_llm([], default='["alter"]')
    assert select_outlier_columns(llm, _df()) == ["alter"]
