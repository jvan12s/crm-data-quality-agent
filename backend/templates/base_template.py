from langchain_core.prompts import ChatPromptTemplate



# Template 

Base_template = """
you are an expert Data Analyst and your task is to analyze the Data given in an CSV file located at {csv_path}.

First you gonna check the data for quality issues like missing values, NaN values and outliers. If you find any issues you will fix them in the next step.
If there are no issues found you will directly start the data analysis. There are a list of KPIs: {kpi} that need to be analyzed. If the KPIs are not directly available from the data you will derive them with appropriate calculations.

With the found kpis you will a report summarizig the insights. 

Optional a specific request is given: {request} that needs to be answered in the report.

"""

base_prompt = ChatPromptTemplate.from_template(Base_template)