import pandas as pd
from typing import Dict
from backend.state import DataReportState
from langchain_core.tools import tool
from backend.models.llm_model import model
from backend.templates.check_template import check_prompt
#from templates.base_template import base_prompt
from langchain_core.messages import HumanMessage
from langchain_core.messages import ToolMessage
from backend.helper import detect_delimiter, llm_judge_outliers, read_csv_auto, select_outlier_columns
import json


#df = pd.read_csv(initial_state["raw_data"])

def create_df_profile(csv_path: str) -> Dict:
    """
    creates a pandas profiling report for the given csv file.
    
    Args:
        csv_path: path of the csv file

    """
    df = read_csv_auto(csv_path)
    schema = {
        col: str(dtype) for col, dtype in df.dtypes.items()
    }
    summary = df.describe(include="all").to_dict()

    # kurze textuelle Beschreibung für das LLM
    columns_desc = ", ".join([
        f"{col} ({dtype})"
        for col, dtype in schema.items()
    ])

    profile_text = (
        f"The dataframe has {df.shape[0]} rows and {df.shape[1]} columns. "
        f"Columns: {columns_desc}."
    )
    #print(summary)
    #print(profile_text)
    #print(schema)


    return {
        "df_schema": schema,
        "df_summary": summary,
        "df_profile": profile_text,
    }

def infer_column_types_with_llm(csv_path, model) -> Dict:
    df = read_csv_auto(csv_path)
    profile = {}
    for col in df.columns:
        series = df[col]
        sample_values = series.dropna().unique()[:10].tolist()
        profile[col] = {
            "dtype": str(series.dtype),
            "non_null_ratio": float(series.notna().mean()),
            "sample_values": [str(v) for v in sample_values],
        }

    prompt = f"""
Du bist ein Data-Engineering-Assistent. 
Unten siehst du Spaltenprofile (Name, aktueller pandas-Datentyp, Beispielwerte, Anteil nicht-null).
Bestimme für jede Spalte, welcher ZIEL-Datentyp fachlich sinnvoll ist.

Erlaubte Zieltypen:
- "Int64"
- "float64"
- "string"
- "boolean"

Gib NUR ein JSON-Objekt zurück, z.B.: 
{{
  "Age": "Int64",
  "Account_balance": "float64",
  "Country": "string"
}}
Schreibe keine Kommentare ins JSON (kein //, kein /* */).
Gib nur gültiges JSON zurück.



Spaltenprofil:
{profile}
"""

    msg = model.invoke([HumanMessage(content=prompt)])
    # hier noch robust JSON parsen
    raw = (msg.content or "").strip()

    if not raw:
        # Fallback: keine Antwort → nichts inferieren
        return {}

    # Falls das Modell z.B. ```json ... ``` zurückgibt, erst säubern
    if raw.startswith("```"):
        # Entfernt ``` oder ```json-Umrandung
        raw = raw.strip("`")
        # häufig steht 'json\n{...}' am Anfang
        if raw.lower().startswith("json"):
            raw = raw[4:].lstrip()

    try:
        inferred_types: Dict[str, str] = json.loads(raw)
    except json.JSONDecodeError as e:
        # Debug-Log, dann konservativ abbrechen
        print("Could not parse JSON from LLM:", e)
        print("Raw content was:", repr(raw))
        return {}
    #print(inferred_types)
    return inferred_types




    
"""
def check(state: DataReportState) -> dict:
    # 1) Prompt aus State bauen
    prompt = CHECK_PROMPT.format(csv_path=state.raw_data)
    messages = [HumanMessage(content=prompt)]

    # 2) LLM mit Tools aufrufen
    response = check_llm.invoke(messages)

    # 3) Tool-Calls auslesen und ausführen
    for call in getattr(response, "tool_calls", []):
        tool_name = call["name"]
        args = call["args"]  # dict
        tool = TOOLS_BY_NAME[tool_name]
        tool_result = tool.invoke(args)
        # Wenn du willst, kannst du tool_result im State speichern

    # 4) Optional: ein zweiter LLM-Call, der die Ergebnisse interpretiert
    # (oder du lässt schon im ersten Call das Final-Answer geben)
    final_content = response.content  # Text mit Bewertung
    # Hier einfach als primitive Heuristik:
    if "low" in final_content.lower():
        overall_quality = "low"
    else:
        overall_quality = "high"

    return {"quality_result": overall_quality}
"""

llm = model

REQUIRED_CHECKS = [
    "checking_missing_values",
    "checking_inconsistent_categories",
    "checking_duplicates",
    "checking_outliers_semantic",
]


def merge_check_results(results: list[dict]) -> dict:
    """Fasst die Ergebnisse aller Prüf-Tools deterministisch zusammen.

    "low", sobald irgendein Ergebnis "low" ist. Issues und Ausreißer-Spalten
    bleiben in der übergebenen Reihenfolge, ohne Duplikate.
    """
    issues: list[str] = []
    outlier_columns: list[str] = []
    low = False
    for res in results:
        if res.get("quality") == "low" or res.get("quality_result") is False:
            low = True
        for issue in res.get("issues", []):
            if issue not in issues:
                issues.append(issue)
        for col in res.get("outlier_columns", []):
            if col not in outlier_columns:
                outlier_columns.append(col)
    return {
        "quality": "low" if low else "high",
        "quality_result": not low,
        "issues": issues,
        "outlier_columns": outlier_columns,
    }


def check(state:DataReportState) -> dict:

    # profile bauen
    profile = create_df_profile(state.raw_data)
    schema = profile["df_schema"]
    summary = profile["df_summary"]
    profile_text = profile["df_profile"]
    #print(profile)

    tools = {
        checking_missing_values.name: checking_missing_values,
        checking_inconsistent_categories.name: checking_inconsistent_categories,
        checking_duplicates.name: checking_duplicates,
        checking_outliers_semantic.name: checking_outliers_semantic,
    }   

    tools_list = list(tools.values())  # nur für model.bind_tools
    
    check_llm = model.bind_tools(tools_list)

    inferred_types = infer_column_types_with_llm(state.raw_data, llm)
    
    initial_prompt = check_prompt #base_prompt + check_prompt
    messages = [HumanMessage(content= initial_prompt.format(csv_path=state.raw_data, kpi=state.kpi, request=state.request, df_schema = schema, df_summary= summary, df_profile= profile_text))]
    check_output = check_llm.invoke(messages)
    print("model invoke erfolgreich im check agent")

    #messages und Tool-Ergebnisse
    new_messages = [check_output]
    results: list[dict] = []
    called: set[str] = set()
    
     # 3) Tool-Calls auslesen und ausführen
    for call in getattr(check_output, "tool_calls", []):
        tool_name = call["name"]
        if tool_name not in tools:
            continue
        # Pfad nie dem LLM überlassen: immer die echte Datei aus dem State
        args = {**call["args"], "csv_path": state.raw_data}
        tool = tools[tool_name]
        tool_result = tool.invoke(args)
        called.add(tool_name)

        if isinstance(tool_result, dict):
            results.append(tool_result)

        # Tool-Result als ToolMessage zur Konversation hinzufügen
        new_messages.append(
            ToolMessage(
                content=str(tool_result),
                tool_call_id=call["id"],  # je nach Modell-Feldname
            )
        )

    # Fallback: jedes vom LLM nicht aufgerufene Pflicht-Tool direkt ausführen
    for name in REQUIRED_CHECKS:
        if name not in called:
            results.append(tools[name].invoke({"csv_path": state.raw_data}))

    # Qualität nur aus den Tool-Ergebnissen, nicht aus dem LLM-Text
    merged = merge_check_results(results)

    return {
        "messages": list(state.messages) + new_messages, 
        "quality": merged["quality"],
        "quality_result": merged["quality_result"],
        "issues": merged["issues"],
        "outlier_columns": merged["outlier_columns"],
        "inferred_types": inferred_types,
        "df_schema": schema,
        "df_summary": summary,
        "df_profile": profile_text,
    }

"""
    missing_check_result = checking_missing_values(state.raw_data)
    nan_check_result = checking_NaN_values(state.raw_data)
    if not missing_check_result or not nan_check_result:
        overall_quality = "low"
        print("test overall quality low")
    else:
        overall_quality = "high"
        print("test overall quality high")
    return {"quality_result": overall_quality}
"""



@tool
def checking_missing_values(csv_path: str) -> Dict: #Tuple[Dict[str, bool], Dict[str, str], Dict[str,str]]:
    
    """
   checks for missing values in the CSV file
    
    Args:
        string csv_path: path of the csv file
        
    Returns:
        quality_result
        quality
        optional issues
    """
    df = read_csv_auto(csv_path)
    missing_values = df.isnull().sum()
    #print(missing_values)
    if missing_values.any():
        return {"quality_result": False, "quality": "low", "issues": ["Missing values found in data."]}
    return {"quality_result": True, "quality": "high"}

@tool
def checking_inconsistent_categories(csv_path: str) -> Dict:
    """
    checks text columns (max. 50 distinct values) for inconsistent spellings,
    e.g. "Premium" vs. "premium" vs. "Premium ".

    Args:
        string csv_path: path of the csv file

    Returns:
        quality_result
        quality
        optional issues
    """
    df = read_csv_auto(csv_path)
    issues = []
    for col in df.columns:
        series = df[col].dropna()
        if series.dtype != object and str(series.dtype) != "string":
            continue
        if series.nunique() > 50:
            continue
        groups: dict[str, set[str]] = {}
        for value in series.unique():
            groups.setdefault(str(value).strip().casefold(), set()).add(str(value))
        variants = []
        for raw in groups.values():
            if len(raw) > 1:
                variants.extend(sorted(raw))
        if variants:
            issues.append(f"Uneinheitliche Schreibweisen in '{col}': {', '.join(variants)}")
    if issues:
        return {"quality_result": False, "quality": "low", "issues": issues}
    return {"quality_result": True, "quality": "high"}

@tool
def checking_duplicates(csv_path: str) -> Dict:
    """
    checks for exact duplicate rows in the CSV file

    Args:
        string csv_path: path of the csv file

    Returns:
        quality_result
        quality
        optional issues
    """
    df = read_csv_auto(csv_path)
    n = int(df.duplicated().sum())
    if n:
        return {"quality_result": False, "quality": "low", "issues": [f"{n} exakte Duplikate gefunden"]}
    return {"quality_result": True, "quality": "high"}

def detect_outliers(csv_path: str, z_threshold: float = 3.0) -> dict:
    """
    Check all relevant numeric columns in a CSV file for extreme outliers
    using Z-score and LLM-based semantic reasoning, and return a quality dict.
    """

    # 1) CSV einlesen
    df = read_csv_auto(csv_path)

    # 2) LLM wählen lassen, welche Spalten sinnvoll sind
    candidate_cols = select_outlier_columns(llm, df)
    if not candidate_cols:
        return {
            "quality_result": True,
            "quality": "high",
            "outlier_columns": [],
        }

    # 3) Nur diese Spalten betrachten und Zeilen droppen, die dort komplett NaN sind
    num_df = df[candidate_cols].dropna(how="all")
    if num_df.empty:
        return {
            "quality_result": True,
            "quality": "high",
            "outlier_columns": [],
        }

    # 4) Z-Score rechnen
    means = num_df.mean()
    stds = num_df.std(ddof=0)
    valid_cols = stds[stds > 0].index
    if len(valid_cols) == 0:
        return {"quality_result": True, "quality": "high", "outlier_columns": []}

    z = (num_df[valid_cols] - means[valid_cols]) / stds[valid_cols]

    # 5) Kandidaten-Ausreißer pro Spalte sammeln
    outliers_per_col: dict[str, list[float]] = {}
    for col in valid_cols:
        mask = z[col].abs() > z_threshold
        if mask.any():
            outliers_per_col[col] = num_df.loc[mask, col].tolist()

    if not outliers_per_col:
        return {"quality_result": True, "quality": "high", "outlier_columns": []}

    # 6) LLM semantisch entscheiden lassen, ob diese Ausreißer wirklich problematisch sind
    problematic_columns: list[str] = []
    for col, vals in outliers_per_col.items():
        if llm_judge_outliers(llm, col):  # llm aus äußerem Scope
            problematic_columns.append(col)

    if problematic_columns:
        return {
            "quality_result": False,
            "quality": "low",
            "issues": [
                f"Problematic outliers in columns: {', '.join(problematic_columns)}."
            ],
            "outlier_columns": problematic_columns,
        }

    # Nur plausible Extremwerte
    return {"quality_result": True, "quality": "high", "outlier_columns": []}


@tool
def checking_outliers_semantic(csv_path: str, z_threshold: float = 3.0) -> dict:
    """
    Thin wrapper around detect_outliers: checks for problematic outliers in a CSV
    and returns a quality assessment dict.
    """
    return detect_outliers(csv_path, z_threshold)