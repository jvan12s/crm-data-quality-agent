from langchain_ollama import ChatOllama

from backend import config

#Model 
#model = OllamaLLM(model = "ministral-3:3b")

model = ChatOllama(
    model=config.OLLAMA_MODEL,          # Name des lokalen Ollama-Modells (siehe config)
    base_url=config.OLLAMA_BASE_URL,    # Ollama-Endpoint (siehe config)
    temperature=0.0,
)
