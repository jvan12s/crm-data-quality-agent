"""Zentrale Konfiguration. Werte kommen aus Umgebungsvariablen (siehe .env.example)."""
import os
from pathlib import Path

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "output"))
# Obergrenze der Antwortlänge (Token) für die KI-Zusammenfassung
OLLAMA_NUM_PREDICT_ANALYSE = int(os.getenv("OLLAMA_NUM_PREDICT_ANALYSE", "400"))
# Typerkennung der Spalten: "pandas" (Standard, deterministisch) oder "llm" (Sprachmodell)
TYPE_INFERENCE = os.getenv("TYPE_INFERENCE", "pandas")
