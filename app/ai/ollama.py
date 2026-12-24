"""Minimal Ollama client. Refuses anything that could send case data off this computer."""
import json, os, urllib.request
from urllib.parse import urlparse

def settings():
    url = os.getenv("AICW_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    chat = os.getenv("AICW_CHAT_MODEL", "gemma3:4b")
    embed = os.getenv("AICW_EMBED_MODEL", "bge-m3")
    if urlparse(url).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Ollama must run on this computer (loopback address only).")
    if any(m.endswith("cloud") for m in (chat, embed)):
        raise ValueError("Cloud models are not allowed for case data.")
    return url, chat, embed

def _post(path, body):
    url = settings()[0]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never via a proxy
    request = urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=600) as response:
            return json.load(response)
    except (OSError, json.JSONDecodeError):
        raise ValueError("Local AI is unavailable. Start Ollama and pull the models (see README.md).")

def embed(texts):
    return _post("/api/embed", {"model": settings()[2], "input": texts})["embeddings"]

def chat(messages):
    body = {"model": settings()[1], "messages": messages, "stream": False,
            "options": {"temperature": 0.1, "num_ctx": 8192}}
    return _post("/api/chat", body)["message"]["content"].strip()

def status():
    url, chat_model, embed_model = settings()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url + "/api/tags", timeout=5) as response:
            names = {m["name"] for m in json.load(response)["models"]}
    except (OSError, ValueError, KeyError):
        return "Ollama is not reachable on this computer."
    return "; ".join(f"{m}: {'installed' if m in names or m + ':latest' in names else 'NOT installed'}"
                     for m in (chat_model, embed_model))
