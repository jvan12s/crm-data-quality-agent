import json
import re

import pandas as pd
from backend import config
from backend.state import DataReportState 
from langchain_core.tools import tool
from backend.models.llm_model import model
from backend.helper import detect_delimiter, safe_invoke, take_llm_warnings
from backend.templates.analyze_template import analyze_prompt
from langchain_core.messages import HumanMessage

def _strip_code_fences(text: str) -> str:
    """Entfernt einen Code-Fence (z. B. ```markdown) am Anfang und ``` am Ende der Antwort."""
    text = re.sub(r"^\s*```[\w-]*[ \t]*\n?", "", text)
    text = re.sub(r"\n?[ \t]*```\s*$", "", text)
    return text.strip()


def _lines(items) -> str:
    return "\n".join(f"- {item}" for item in items) if items else "(keine)"


AI_UNAVAILABLE_NOTE = (
    "*KI-Zusammenfassung nicht verfügbar: Das Sprachmodell hat eine fehlerhafte Antwort geliefert. "
    "Die berechneten Kennzahlen unten sind vollständig.*"
)


def analysis(state:DataReportState) -> dict:
    """
    Lässt das LLM eine kurze Zusammenfassung schreiben, die ausschließlich auf den
    berechneten Kennzahlen (`kpi_results`), den Befunden der Qualitätsprüfung
    (`issues`) und den Bereinigungsschritten (`performed_action`) beruht.

    Das LLM rechnet selbst nichts; welche Zahlen im Text belegt sind, prüft der
    Report-Knoten anschließend deterministisch.

    Returns:
        {"analysis_text": str} – Markdown ohne umschließende Code-Fences.
    """

    messages = analyze_prompt.format_messages(
        request=state.request or "(keine Fragestellung angegeben)",
        kpi_results=json.dumps(state.kpi_results or {}, ensure_ascii=False),
        issues=_lines(state.issues),
        performed_action=_lines(state.performed_action),
    )
    take_llm_warnings()  # Reste früherer Aufrufe verwerfen
    # Antwortlänge technisch begrenzen. `options` ersetzt die Konstruktor-Optionen von ChatOllama
    # vollständig, daher wird die Temperatur hier erneut gesetzt.
    limited = model.bind(options={"temperature": 0.0, "num_predict": config.OLLAMA_NUM_PREDICT_ANALYSE})
    response = safe_invoke(limited, messages, context="KI-Zusammenfassung")
    if response is None:
        return {"analysis_text": AI_UNAVAILABLE_NOTE, "llm_warnings": take_llm_warnings()}
    content = response.content if isinstance(response.content, str) else str(response.content)
    return {"analysis_text": _strip_code_fences(content)}


#def analyze_profile(df_schema: dict, df_summary: str, df_profile: str) -> dict:
    