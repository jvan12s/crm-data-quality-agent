from langchain_core.prompts import ChatPromptTemplate



# Check Template 

Check_template = """
you are an expert Data Analyst and your task is to check, if the given Dataframe df from the state is of good quality. 
The structure of the data is described by {df_schema}, {df_summary} and {df_profile}. Use this information to understand the data.

You MUST use the provided tools to analyse the CSV at {csv_path}.

- Use `checking_missing_values` to check for missing values.
- Use `checking_NaN_values` to check for NaN values.
- Use `checking_outliers` to check for outliers. Analyze the column names in particular and think critically about whether 
    outliers could occur there. Outliers are unlikely in numeric columns such as “account_balance,” but more likely in “number of logins.” 
    Ignore columns where the name indicates that outliers are unlikely (e.g., IDs, balances, etc.).

Always call the necessary tools directly. Do not ask the user for the CSV path again.
CSV path: {csv_path}
Request: {request}

The result of your check should be a quality_result in the state with either "low" or "high".

"""

check_prompt = ChatPromptTemplate.from_template(Check_template)
