"""Gemeinsame Test-Infrastruktur: Fake-LLM und temporärer Output-Ordner.

Tests rufen nie Ollama oder das Netzwerk auf.
"""
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class RuleBasedFakeLLM(BaseChatModel):
    """Regelbasiertes Fake-LLM.

    rules: Liste aus (Schlüsselwort, Antwort). Eine Exception-Instanz als Antwort (auch als default) wird geworfen. Die erste Regel, deren Schlüsselwort
    (case-insensitive) im Text der letzten Nachricht vorkommt, liefert die Antwort.
    Antworten als str werden zu AIMessage(content=str), AIMessage-Objekte
    (z. B. mit tool_calls) werden unverändert (als Kopie) zurückgegeben.
    """

    rules: list = []
    default: Any = ""
    calls: list = []

    @property
    def _llm_type(self) -> str:
        return "rule-based-fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        content = messages[-1].content if messages else ""
        text = content if isinstance(content, str) else str(content)
        self.calls.append(text)
        answer = self.default
        for keyword, response in self.rules:
            if keyword.lower() in text.lower():
                answer = response
                break
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, AIMessage):
            msg = answer.model_copy(deep=True)
        else:
            msg = AIMessage(content=answer)
        return ChatResult(generations=[ChatGeneration(message=msg)])


_LLM_TARGETS = [
    "backend.models.llm_model.model",
    "backend.agents.data_check_agent.model",
    "backend.agents.data_check_agent.llm",
    "backend.agents.data_preprocess_agent.model",
    "backend.agents.data_analysis_agent.model",
]


@pytest.fixture
def fake_llm(monkeypatch):
    """Fabrik make(rules, default="") -> RuleBasedFakeLLM; setzt die Instanz in allen LLM-Modulen."""

    def make(rules, default=""):
        llm = RuleBasedFakeLLM(rules=list(rules), default=default, calls=[])
        for target in _LLM_TARGETS:
            monkeypatch.setattr(target, llm)
        return llm

    return make


@pytest.fixture
def tmp_output(monkeypatch, tmp_path):
    """Leitet backend.config.OUTPUT_DIR (und jede Modulkopie) auf tmp_path/output um."""
    import sys

    from backend import config

    out = tmp_path / "output"
    monkeypatch.setattr(config, "OUTPUT_DIR", out)
    for name, mod in list(sys.modules.items()):
        if name.startswith(("backend.", "frontend")) and mod is not None and "OUTPUT_DIR" in vars(mod):
            monkeypatch.setattr(mod, "OUTPUT_DIR", out)
    return out
