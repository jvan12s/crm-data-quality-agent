from backend.state import DataReportState
from typing import Literal
    
def quality_router(state: DataReportState) -> Literal["low", "high"]:
    # Zugriff per Attribut, nicht per get()
    quality = getattr(state, "quality", None)

    if quality == "low":
        print("ROUTER DECISION: low")
        return "low"
    elif quality == "high":
        print("ROUTER DECISION: high")
        return "high"
    else:
        return "low"