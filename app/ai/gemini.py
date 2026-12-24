"""Gemini REST client for the investigation chat."""
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from dotenv import load_dotenv

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

def chat(messages):
    load_dotenv(Path.cwd() / "gemini-credentials.env")
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY in gemini-credentials.env.")
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] in ("user", "assistant"):
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
    body = {"system_instruction": {"parts": [{"text": system}]}, "contents": contents}
    data = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    req = Request(URL, data=data, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=60) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Gemini API returned HTTP {exc.code}. Check the key and free-tier quota.") from None
    except (URLError, TimeoutError):
        raise RuntimeError("Could not connect to Gemini. Check your network.") from None
    try:
        parts = result["candidates"][0]["content"]["parts"]
        answer = "".join(part.get("text", "") for part in parts).strip()
    except (KeyError, IndexError, TypeError):
        answer = ""
    if not answer:
        raise RuntimeError("Gemini returned no text. Try another question.")
    return answer
