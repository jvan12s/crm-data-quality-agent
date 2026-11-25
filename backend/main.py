#from typing import Literal, TypedDict, List, Optional
from backend.state import DataReportState 
from backend.routing import quality_router
from langgraph.graph import StateGraph
from backend.agents import data_check_agent
from backend.agents import data_preprocess_agent
from backend.agents import kpi_agent
from backend.agents import data_analysis_agent
from backend.agents import data_report_agent




#chain = base_prompt | model 

#erg = chain.invoke(initial_state)
#print(erg)

workflow = StateGraph(DataReportState)

workflow.add_node("Check", data_check_agent.check)
workflow.add_node("preprocess", data_preprocess_agent.fix)
workflow.add_node("kpi", kpi_agent.kpi)
workflow.add_node("analysis", data_analysis_agent.analysis)
workflow.add_node("report", data_report_agent.report)


workflow.set_entry_point("Check")

workflow.add_conditional_edges("Check", quality_router, {
    "low": "preprocess",
    "high": "kpi"
})

workflow.add_edge("preprocess", "kpi")
workflow.add_edge("kpi", "analysis")
workflow.add_edge("analysis", "report")



workflow.set_finish_point("report")

app = workflow.compile()

#from IPython.display import Image, display

# Generate a visualization of the workflow graph
#display(Image(app.get_graph().draw_png()))


#result = app.invoke(initial_state)