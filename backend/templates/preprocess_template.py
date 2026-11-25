from langchain_core.prompts import ChatPromptTemplate



# Preprocess Template 

preprocess_template = """
you are an expert Data Analyst and your task is to fix the found issues in the given data. 

You gonna get the data and the found issues. First you use the tool "create_preprocessed_file" to create a copy of the raw data and where you will perform the fixes on. 

With that information you gonna use the tools to fix the issues in the new created copy of the data. 

You MUST use the provided tools to fix the data in the CSV at {processed_data}.
- Use `fix_missing_values` to fix missing values.
- Use `fix_NaN_values` to fix NaN values.
- Use `fix_outliers` to fix outliers.

The result of your operation should be a path of the preprocessed file as a string. This path will be saved in the state.

{csv_path} is the path to the raw data file.
{issues} is the list of found issues in the data
{processed_data} is the path where you should save the preprocessed data file.
"""

preprocess_prompt = ChatPromptTemplate.from_template(preprocess_template)