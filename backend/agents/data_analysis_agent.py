import pandas as pd
from backend.state import DataReportState 
from langchain_core.tools import tool
from backend.models.llm_model import model
from backend.helper import detect_delimiter
from backend.templates.analyze_template import analyze_prompt
from langchain_core.messages import HumanMessage

def analysis(state:DataReportState) -> dict:
    """
    Analysiert ein zuvor berechnetes Profil eines Pandas-DataFrames mithilfe
    eines Large Language Models und erzeugt einen strukturierten Analyse-Report
    als Text.

    Die Funktion erwartet ein bereits vorliegendes Profil der Daten
    (z. B. Kennzahlen aus `describe()`, Missing-Value-Raten, Korrelationen
    oder ein Pandas-Profiling-Output) und übergibt dieses an ein LLM.
    Das Modell interpretiert daraufhin die Datenstruktur, hebt Auffälligkeiten
    und Muster hervor (z. B. Ausreißer, starke Korrelationen, Datenqualitäts-
    probleme) und formuliert daraus einen verständlichen, gegliederten Bericht.

    Args:
        profile:
            Ein Dictionary mit aggregierten Profilinformationen zum DataFrame.
            Typische Inhalte sind z. B.:
            - Spaltennamen und Datentypen
            - Basisstatistiken (Minimum, Maximum, Mittelwert, Quantile)
            - Anteile fehlender Werte pro Spalte
            - Korrelationen zwischen numerischen Variablen
            - ggf. weitere, vorverarbeitete Profilinformationen

    Returns:
       Gib deine Antwort ausschließlich als gültigen Markdown-Text zurück.
       Kein JSON, keine zusätzlichen Felder, keine erklärenden Sätze.
       Die Ausgabe ist genau der Reporttext, der in einem Markdown-Renderer
       angezeigt wird.
    """

    #print(state.df_profile)
    initial_prompt = analyze_prompt 
    messages = [HumanMessage(content= initial_prompt.format( issues = state.issues, processed_data= state.processed_data, kpi=state.kpi, request=state.request, df_schema = state.df_schema, df_summary= state.df_summary, df_profile= state.df_profile))]
    report = model.invoke(messages)
    #print(report.content)
    return {"report": report.content}


#def analyze_profile(df_schema: dict, df_summary: str, df_profile: str) -> dict:
    