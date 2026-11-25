# app.py
import streamlit as st
from pathlib import Path

from backend.main import app as graph_app
from backend.state import DataReportState  # an deine Struktur anpassen

st.title("Lokaler Analytics-Agent")

uploaded_file = st.file_uploader("Lade eine CSV-Datei hoch", type=["csv"])
kpi_input = st.text_input("Gewünschte KPIs (kommagetrennt, optional)", value="z.B. Customer Churn Rate, Average Revenue Per User, Customer Lifetime Value")

if st.button("Analyse starten"):
    if uploaded_file is None:
        st.error("Bitte zuerst eine CSV-Datei hochladen.")
    else:
        # 1) data-Ordner im Projektroot sicherstellen
        data_dir = Path("data")          # → ./data relativ zum Projektroot
        data_dir.mkdir(parents=True, exist_ok=True)

        # 2) Datei im data-Ordner speichern
        csv_path = data_dir / uploaded_file.name
        csv_path.write_bytes(uploaded_file.getvalue())

        # 3) KPIs aus Textfeld in Liste umwandeln
        kpis = [k.strip() for k in kpi_input.split(",") if k.strip()]

        # 4) Initialen State für deinen LangGraph-Flow bauen
        initial_state = DataReportState (
            request="Provide insights on customer churn and suggest strategies to improve retention.",
            messages = [],
            quality="low",
            quality_result=False,
            kpi=["Customer Churn Rate", "Average Revenue Per User", "Customer Lifetime Value"],
            raw_data= str(csv_path),
            processed_data=None,
            report=None,
            issues=[],
            performed_action=[]
            )


     #   """
     #   initial_state = DataReportState(
     #       raw_data=str(csv_path),   # Pfad zur gespeicherten Datei
     #       processed_data="",        # wird im Flow gesetzt
     #       inferred_types=None,
     #       issues=[],
     #       kpis=kpis,
     #   )
     #   """
        st.info("Starte Analyse…")
        result = graph_app.invoke(initial_state)

        st.success("Analyse abgeschlossen.")
        report = result.get("report")
        st.subheader("Analysebericht")
        st.markdown(report, unsafe_allow_html=False)
        #st.write("Report:", {result['report']})

