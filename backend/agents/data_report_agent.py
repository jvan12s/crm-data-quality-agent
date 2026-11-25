from backend.state import DataReportState
from backend.report_builder import build_report

def report(state:DataReportState) -> dict:
    """Baut den Markdown-Report deterministisch um die KI-Zusammenfassung und prüft deren Zahlen."""
    text, unverified = build_report(state.analysis_text or "", state.kpi_results, state.issues,
                                    state.performed_action,
                                    llm_warnings=state.llm_warnings)
    return {"report": text, "unverified_numbers": unverified}
