"""Testbare Hilfsfunktionen für die Streamlit-Oberfläche (ohne Streamlit-Import)."""
import re
from pathlib import Path

import httpx
import ollama
import pandas as pd

from backend import config
from backend.node_labels import NODE_LABELS  # noqa: F401  (Re-Export für die Oberfläche)
from backend.state import DataReportState

KPI_COLUMNS = ["KPI", "Wert", "Einheit", "Basis n", "Formel"]


def parse_kpis(text: str) -> list[str]:
    """Komma-getrennte KPI-Namen; trimmt und entfernt leere Einträge."""
    return [k.strip() for k in (text or "").split(",") if k.strip()]


def safe_upload_path(output_dir: Path, filename: str) -> Path:
    """Zielpfad `output_dir/uploads/<Basisname>`; Pfadanteile und Sonderzeichen werden entfernt."""
    base = re.split(r"[\\/]", filename or "")[-1]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", base).lstrip(".") or "upload.csv"
    folder = Path(output_dir) / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def build_initial_state(csv_path: str, request: str, kpis: list[str]) -> DataReportState:
    return DataReportState(raw_data=csv_path, request=request, kpi=list(kpis))


def kpi_table(kpi_results: dict) -> pd.DataFrame:
    """Tabelle der berechenbaren KPIs."""
    rows = [
        [k.get("name"), k.get("wert"), k.get("einheit"), k.get("basis_n"), k.get("formel")]
        for k in (kpi_results or {}).get("kpis") or []
        if k.get("berechenbar")
    ]
    return pd.DataFrame(rows, columns=KPI_COLUMNS)


def friendly_error(exc: Exception) -> str:
    """Verständliche deutsche Fehlermeldung für typische Ollama-Probleme."""
    model = config.OLLAMA_MODEL
    text = str(exc).lower()
    if isinstance(exc, ollama.ResponseError) and (exc.status_code == 404 or "not found" in text):
        return (f"Das Modell `{model}` ist nicht installiert. "
                f"Bitte mit `ollama pull {model}` herunterladen und die Analyse erneut starten.")
    if isinstance(exc, (ConnectionError, httpx.ConnectError)) or "connection refused" in text:
        return (f"Ollama ist nicht erreichbar. Bitte Ollama starten und das Modell `{model}` "
                f"laden (`ollama pull {model}`).")
    if "not found" in text and "model" in text:
        return (f"Das Modell `{model}` ist nicht installiert. "
                f"Bitte mit `ollama pull {model}` herunterladen und die Analyse erneut starten.")
    return f"Die Analyse ist fehlgeschlagen ({type(exc).__name__}): {exc}"
