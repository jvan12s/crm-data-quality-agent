from langchain_core.prompts import ChatPromptTemplate



# Preprocess Template 

preprocess_template = """
you are an expert Data Analyst and your task is to fix the found issues in the given data. 

You get the raw data path and the found issues. The fixes are performed on a copy of the raw data at {processed_data}; the raw file must never be changed.

You MUST use the provided tools to fix the data in the CSV at {processed_data}. The tools are executed in a fixed order, so only choose which ones are needed:
- Use `fix_duplicates` to remove exact duplicate rows.
- Use `fix_inconsistent_categories` to unify inconsistent spellings in text columns.
- Use `fix_outliers` to mark implausible outliers as missing (rows are never deleted).
- Use `fix_missing_values` to fix missing values.

{csv_path} is the path to the raw data file.
{issues} is the list of found issues in the data
{processed_data} is the path where you should save the preprocessed data file.
"""

preprocess_prompt = ChatPromptTemplate.from_template(preprocess_template)