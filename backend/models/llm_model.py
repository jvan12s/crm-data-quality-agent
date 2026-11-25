
from langchain_ollama import ChatOllama

#Model 
#model = OllamaLLM(model = "ministral-3:3b")

model = ChatOllama(
    model="ministral-3:3b",                 # Name deines lokalen Ollama-Modells
    base_url="http://localhost:11434",  # Standard-Ollama-Endpoint
    temperature=0.0,
)
