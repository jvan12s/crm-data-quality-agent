# app.py – Streamlit-Oberfläche. Start: streamlit run frontend/app.py
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # damit `streamlit run frontend/app.py` die Pakete findet
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from backend import config  # noqa: E402
from frontend.ui_helpers import (  # noqa: E402
    NODE_LABELS, build_initial_state, friendly_error, kpi_table, parse_kpis, safe_upload_path,
)

st.set_page_config(page_title="CRM Data Quality Agent", page_icon="📊", layout="centered")

DEMO_CSV = ROOT / "data" / "demo_kunden.csv"
DEFAULT_REQUEST = "Welche Kundengruppen sollten wir priorisieren, und wo gibt es Auffälligkeiten?"
DEFAULT_KPIS = "Churn Rate, ARPU, CLV, Aktive-Kunden-Quote"


def run_analysis(csv_path: str, request: str, kpis: list[str]) -> dict:
    """Streamt den Graphen, zeigt je Knoten die Laufzeit und gibt den zusammengeführten Endzustand zurück."""
    from backend.main import app as graph_app  # erst hier: der Import lädt das Modell-Backend

    final: dict = {}
    start = last = time.perf_counter()
    with st.status("Analyse läuft (dauert auf der CPU einige Minuten) …", expanded=True) as status:
        try:
            for update in graph_app.stream(build_initial_state(csv_path, request, kpis), stream_mode="updates"):
                now = time.perf_counter()
                for node, values in update.items():
                    values = values or {}
                    final.update({k: v for k, v in values.items() if k != "llm_warnings"})
                    final["llm_warnings"] = final.get("llm_warnings", []) + list(values.get("llm_warnings") or [])
                    st.write(f"{NODE_LABELS.get(node, node)}: {now - last:.1f} s")
                last = now
        except Exception:
            status.update(label="Analyse fehlgeschlagen", state="error", expanded=False)
            raise
        total = time.perf_counter() - start
        status.update(label=f"Analyse abgeschlossen in {total:.0f} s", state="complete", expanded=False)
    final["_total"] = total
    return final


def show_results(result: dict) -> None:
    st.success(f"Analyse abgeschlossen in {result['_total']:.0f} s")
    tab_report, tab_kpi, tab_quality = st.tabs(["Report", "Kennzahlen", "Datenqualität & Bereinigung"])
    report = result.get("report") or ""

    with tab_report:
        unverified = result.get("unverified_numbers") or []
        if unverified:
            st.warning("Nicht verifizierte Zahlen in der KI-Zusammenfassung (mit ⚠ markiert): "
                       + ", ".join(unverified))
        st.markdown(report)
        st.download_button("report.md herunterladen", report, file_name="report.md", mime="text/markdown")

    with tab_kpi:
        table = kpi_table(result.get("kpi_results") or {})
        if table.empty:
            st.info("Keine KPI berechenbar.")
        else:
            st.dataframe(table, hide_index=True, width="stretch")
        for k in (result.get("kpi_results") or {}).get("kpis") or []:
            if not k.get("berechenbar"):
                st.caption(f"Nicht berechenbar: {k.get('name')} – {k.get('grund')}")

    with tab_quality:
        for warning in result.get("llm_warnings") or []:
            st.info(warning)
        st.subheader("Befunde")
        for issue in result.get("issues") or []:
            st.markdown(f"- {issue}")
        if not result.get("issues"):
            st.caption("Keine Befunde.")
        st.subheader("Durchgeführte Bereinigung")
        for action in result.get("performed_action") or []:
            st.markdown(f"- {action}")
        if not result.get("performed_action"):
            st.caption("Keine Änderungen vorgenommen.")
        processed = result.get("processed_data")
        if processed and Path(str(processed)).is_file():
            st.download_button("Bereinigte CSV herunterladen", Path(processed).read_bytes(),
                               file_name="bereinigt.csv", mime="text/csv")


st.title("CRM Data Quality Agent")
st.caption("Prüft eine Kunden-CSV, bereinigt sie, berechnet KPIs und formuliert einen Report – lokal mit Ollama.")

uploaded_file = st.file_uploader("CSV-Datei hochladen", type=["csv"])
if uploaded_file is not None:
    st.session_state.pop("use_demo", None)  # die hochgeladene Datei gilt
if st.button("Beispieldaten verwenden"):
    st.session_state["use_demo"] = True
if uploaded_file is None and st.session_state.get("use_demo"):
    st.info("Beispieldaten `data/demo_kunden.csv` werden verwendet.")
    if st.button("Beispieldaten abwählen"):
        st.session_state.pop("use_demo", None)
        st.rerun()


def current_source() -> str | None:
    if uploaded_file is not None:
        return f"upload:{uploaded_file.name}:{uploaded_file.size}"
    return "demo" if st.session_state.get("use_demo") else None


request = st.text_area("Fragestellung", value=DEFAULT_REQUEST)
kpi_input = st.text_input("KPIs (kommagetrennt)", value=DEFAULT_KPIS)

if st.button("Analyse starten", type="primary"):
    st.session_state.pop("result", None)
    st.session_state.pop("result_inputs", None)
    if uploaded_file is not None:
        csv_path = safe_upload_path(config.OUTPUT_DIR, uploaded_file.name)
        csv_path.write_bytes(uploaded_file.getvalue())
    elif st.session_state.get("use_demo"):
        csv_path = DEMO_CSV
    else:
        csv_path = None
        st.error("Bitte eine CSV-Datei hochladen oder die Beispieldaten verwenden.")
    if csv_path is not None:
        try:
            st.session_state["result"] = run_analysis(str(csv_path), request, parse_kpis(kpi_input))
            st.session_state["result_inputs"] = (request, kpi_input, current_source())
        except Exception as exc:  # noqa: BLE001 – jede Störung soll als Meldung statt Stacktrace erscheinen
            st.error(friendly_error(exc))

if "result" in st.session_state:
    if st.session_state.get("result_inputs") != (request, kpi_input, current_source()):
        st.caption("Ergebnis stammt vom letzten Lauf mit anderen Eingaben.")
    show_results(st.session_state["result"])
