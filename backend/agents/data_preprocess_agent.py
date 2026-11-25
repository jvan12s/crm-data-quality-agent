import pandas as pd
from backend.agents.data_check_agent import create_df_profile
from backend.state import DataReportState 
from langchain_core.tools import tool
from backend.models.llm_model import model
from backend.templates.preprocess_template import preprocess_prompt
from langchain_core.messages import HumanMessage, ToolMessage
from backend.helper import detect_delimiter
from typing import Dict

#path preprocessed data
preprocess_path = "Test_daten/"

def coerce_types(processed_data: str, inferred: Dict[str, str]):
    sep = detect_delimiter(processed_data)
    df = pd.read_csv(processed_data, sep=sep)
    for col, t in inferred.items():
        if col not in df.columns:
            continue
        if t in ["integer", "float", "numeric"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            print(f"Coerced column {col} to numeric")

        elif t == "datetime":
            df[col] = pd.to_datetime(df[col], errors="coerce")
            print(f"Coerced column {col} to datetime")

        elif t == "boolean":
            df[col] = df[col].astype("boolean")
            print(f"Coerced column {col} to boolean")
        # "categorical" und "text" lässt du als String/object bzw. "string" Dtype
    df.to_csv(processed_data, index=False, sep=sep)

    return {"performed_action": "types coerced"}


def fix(state:DataReportState) -> dict:
    #test inferred types
    print("typen infered:", state.inferred_types)
    sep = detect_delimiter(state.raw_data)
    df = pd.read_csv(state.raw_data, sep=sep)
    preprocessed_file_path = preprocess_path + "preprocessed_data.csv"
    df.to_csv(preprocessed_file_path, index=False, sep=sep)
    state.processed_data = preprocessed_file_path

    # Fix datatypes before fixing other issues
    coerce_types(state.processed_data, state.inferred_types)                            

    tools = {
        fix_missing_values.name: fix_missing_values,
        fix_NaN_values.name: fix_NaN_values,
        fix_outliers.name: fix_outliers,
    }   

    tools_list = list(tools.values())  # nur für model.bind_tools

    fix_llm = model.bind_tools(tools_list)
    messages = [HumanMessage(content= preprocess_prompt.format(csv_path=state.raw_data, issues = state.issues, processed_data= state.processed_data))]
    ai_msg = fix_llm.invoke(messages)
    messages.append(ai_msg)
    print("model invoke erfolgreich im preprocess agent")

    for call in getattr(ai_msg, "tool_calls", []):
        tool_name = call["name"]
        args = call["args"]  # dict
        tool = tools[tool_name]
        tool_result = tool.invoke(args)

        messages.append(
        ToolMessage(
            content=str(tool_result),
            tool_call_id=call["id"],
            name=tool_name,
            )
        )
        
    final_msg = fix_llm.invoke(messages)
    #final_content = final_msg.content

    # profile bauen
    profile = create_df_profile(state.processed_data)
    schema = profile["df_schema"]
    summary = profile["df_summary"]
    profile_text = profile["df_profile"]

    #print(final_content)
    return  { 
        "df_schema": schema,
        "df_summary": summary,
        "df_profile": profile_text, 
        }

    """
    missing_fixed_state = fix_missing_values(state)
    nan_fixed_state = fix_NaN_values(missing_fixed_state)
    outlier_fixed_state = fix_outliers(nan_fixed_state)
    return {**state,"processed_data": outlier_fixed_state}
    """

@tool
def fix_missing_values(processed_data: str,
                       col_threshold: float = 0.7) -> dict:
    """
    Fix missing values in a CSV file.

    Strategy:
    - Drop columns with > col_threshold fraction of missing values.
    - For remaining numeric columns: impute missing values with the column median.
    - For remaining non-numeric columns: impute missing values with the most
      frequent value (mode).

    Args:
        processed_data: Path to the CSV file to clean.
        col_threshold: Maximum allowed fraction of missing values per column
                       before the column is dropped (default: 0.5).

    Returns:
        dict with:
        - "quality_result": bool (True if missing values handled successfully)
        - "quality": str ("high" after imputation)
        - "issues": Optional[list[str]] (notes about dropped columns)
        - "processed_data": str (path to the cleaned CSV file)
    """
    sep = detect_delimiter(processed_data)
    df = pd.read_csv(processed_data, sep=sep)

    issues: list[str] = []

    # 1) Missing ratio per column
    missing_ratio = df.isna().mean()  # Series: col -> fraction of NaN 

    # 2) Drop columns with too many missing values
    cols_to_drop = missing_ratio[missing_ratio > col_threshold].index.tolist()
    if cols_to_drop:
        df = df.drop(columns=cols_to_drop)
        issues.append(
            f"Dropped columns with > {col_threshold:.0%} missing values: "
            + ", ".join(cols_to_drop)
        )

    # 3) Separate numeric and non-numeric columns
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    cat_cols = df.columns.difference(num_cols).tolist()

    # 4) Numeric columns: impute with median (robust gegen Ausreißer) 
    if num_cols:
        medians = df[num_cols].median()
        df[num_cols] = df[num_cols].fillna(medians)

    # 5) Categorical columns: impute with mode per column 
    for col in cat_cols:
        if df[col].isna().any():
            mode = df[col].mode(dropna=True)
            if not mode.empty:
                df[col] = df[col].fillna(mode.iloc[0])
            else:
                # Fallback, wenn keine Mode bestimmbar ist
                df[col] = df[col].fillna("Unknown")
            issues.append(f"Imputed missing values in column '{col}' with mode/Unknown.")
    
    df.to_csv(processed_data, index=False, sep=sep)
    print(issues)
    """
    
    # 6) Save cleaned CSV to a new file (oder überschreiben, wenn du willst)
    cleaned_path = processed_data  # oder z. B. processed_data.replace(".csv", "_cleaned.csv")
    df.to_csv(cleaned_path, index=False, sep=sep)
    """
    return {
        "quality_result": True,
        "quality": "high",
        "issues": issues or ["Missing values imputed successfully."],
        "processed_data": processed_data,
        "performed_action": ["fix_missing_values"],
    }


@tool
def fix_NaN_values(processed_data: str):
    """
    fixes NaN values in the CSV file.
    Args:
        processed_data: path of the csv file
        
    Returns:
       None
    """
    #df = pd.read_csv(processed_data)
   # df = df.fillna(method="ffill", inplace=True)
    #df.to_csv(processed_data, index=False, sep=sep)

    return {"performed_action": ["fix_missing_values"],}

@tool
def fix_outliers(processed_data: str):
    """
    fixes outliers in numeric columns of a CSV file.
    Args:
        processed_data: path of the csv file
        
    Returns:
       None
    """

    sep = detect_delimiter(processed_data)
    df = pd.read_csv(processed_data, sep=sep)

    numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
    for col in numeric_cols:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        df = df[(df[col] >= lower_bound) & (df[col] <= upper_bound)]

    df.to_csv(processed_data, index=False, sep=sep)

    return {"performed_action": ["fix_outliers"]}



