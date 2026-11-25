"""Führt die Pipeline auf einer CSV aus, misst die Dauer je Knoten und schreibt den Report.

Aufruf:
    .venv/bin/python scripts/run_pipeline.py data/demo_kunden.csv \\
        --kpi "Churn Rate, ARPU, CLV, Aktive-Kunden-Quote" --frage "Welche Kundengruppen sollten wir priorisieren?"
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # direkter Aufruf als Skript: Projektwurzel importierbar machen
    sys.path.insert(0, str(ROOT))

from backend import config  # noqa: E402

NODE_LABELS = {
    "Check": "Datenqualität prüfen",
    "preprocess": "Bereinigung",
    "kpi": "Kennzahlen berechnen",
    "analysis": "KI-Analyse",
    "report": "Report erstellen",
}


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CSV prüfen, bereinigen, KPIs berechnen und Report schreiben.")
    parser.add_argument("csv", help="Pfad zur CSV-Datei")
    parser.add_argument("--kpi", default="", help='KPIs, durch Komma getrennt, z. B. "Churn Rate, ARPU"')
    parser.add_argument("--frage", default="", help="Fragestellung für die Zusammenfassung")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    from backend.main import app
    from backend.state import DataReportState

    kpis = [k.strip() for k in args.kpi.split(",") if k.strip()]
    state = DataReportState(raw_data=args.csv, kpi=kpis, request=args.frage)

    final: dict = {}
    start = last = time.perf_counter()
    for update in app.stream(state, stream_mode="updates"):
        now = time.perf_counter()
        for node, values in update.items():
            print(f"{NODE_LABELS.get(node, node)}: {now - last:.1f} s")
            final.update(values or {})
        last = now
    print(f"Gesamt: {time.perf_counter() - start:.1f} s")

    out_dir = Path(config.OUTPUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.md"
    path.write_text(final.get("report") or "", encoding="utf-8")
    print(f"Report geschrieben: {path}")

    unverified = final.get("unverified_numbers") or []
    if unverified:
        print("Nicht verifizierte Zahlen: " + ", ".join(unverified))
    else:
        print("Nicht verifizierte Zahlen: keine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
