import operator

from pydantic import BaseModel
from typing import Any, Literal, List, Optional, Dict
from typing import Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph import add_messages




#state

quality = Literal[
    "high", 
    "medium", 
    "low"
]

QualityLevel = quality  # Alias, weil das Feld unten ebenfalls "quality" heißt


class DataReportState(BaseModel):
    request: str = ""
    messages: Annotated[List[BaseMessage], add_messages] = []
    quality: QualityLevel = "low"
    quality_result: bool = False
    kpi: List[str] = []
    kpi_results: Optional[dict] = None
    raw_data: Any = None       # z. B. DataFrame oder Pfad
    processed_data: Any = None
    report: str | None = None
    analysis_text: Optional[str] = None
    unverified_numbers: List[str] = []
    issues: List[str] = []
    outlier_columns: List[str] = []
    performed_action: List[str] = []
    llm_warnings: Annotated[List[str], operator.add] = []
    df_schema: Optional[dict] = None
    df_summary: Optional[dict] = None
    df_profile: str =  ""
    inferred_types: Optional[Dict[str, str]] = None
