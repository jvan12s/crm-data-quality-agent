from langchain_core.messages import AIMessage, HumanMessage


def test_fake_llm_regeln_default_und_toolcalls(fake_llm):
    tool_msg = AIMessage(content="", tool_calls=[{"name": "t", "args": {}, "id": "1"}])
    llm = fake_llm([("alpha", "A"), ("beta", tool_msg)], default="D")

    assert llm.invoke([HumanMessage(content="Alpha da")]).content == "A"
    assert llm.invoke([HumanMessage(content="nix"), HumanMessage(content="BETA")]).tool_calls[0]["name"] == "t"
    assert llm.invoke([HumanMessage(content="alpha"), HumanMessage(content="x")]).content == "D"
    assert llm.bind_tools([]) is llm
    assert len(llm.calls) == 3


def test_fake_llm_ersetzt_modul_variablen(fake_llm):
    from backend.agents import data_check_agent, data_analysis_agent

    llm = fake_llm([])
    assert data_check_agent.model is llm and data_check_agent.llm is llm
    assert data_analysis_agent.model is llm


def test_tmp_output(tmp_output):
    from backend import config

    assert config.OUTPUT_DIR == tmp_output
