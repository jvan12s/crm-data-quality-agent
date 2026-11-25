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


class DataReportState(BaseModel):
    request: str
    messages: Annotated[List[BaseMessage], add_messages]
    quality: quality
    quality_result: bool
    kpi: List[str] = []
    raw_data: Any = None       # z. B. DataFrame oder Pfad
    processed_data: Any = None
    report: str | None = None
    issues: List[str]
    performed_action: List[str] = []
    df_schema: Optional[dict] = None
    df_summary: dict =  None
    df_profile: str =  ""
    inferred_types: Dict = None
    
"""
#initial state
df = "Test_daten/beispiel.csv"

initial_state = DataReportState (
    request="Provide insights on customer churn and suggest strategies to improve retention.",
    messages = [],
    quality="low",
    quality_result=False,
    kpi=["Customer Churn Rate", "Average Revenue Per User", "Customer Lifetime Value"],
    raw_data= df,
    processed_data=None,
    report=None,
    issues=[],
    performed_action=[]

)
"""


