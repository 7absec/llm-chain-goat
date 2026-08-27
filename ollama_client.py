"""
Thin wrapper around a local Ollama instance.

Nothing exotic here on purpose: this file is the "real LLM" boundary of the
playground. Every chain below builds its own system prompt / tool-calling
loop around this function. Keeping it minimal means the vulnerabilities you
find live in the *application* code (chains/*.py), not in this client.
"""
import os
import requests

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")


class OllamaError(RuntimeError):
    pass


def chat(messages, model=None, temperature=0.2):
    """
    messages: list of {"role": "system"|"user"|"assistant", "content": str}
    Returns the assistant's reply text.
    """
    payload = {
        "model": model or OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    try:
        resp = requests.post(f"{OLLAMA_HOST}/api/chat", json=payload, timeout=120)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise OllamaError(
            f"Could not reach Ollama at {OLLAMA_HOST}. Is `ollama serve` running "
            f"and have you pulled a model (`ollama pull {OLLAMA_MODEL}`)? ({e})"
        )
    data = resp.json()
    return data.get("message", {}).get("content", "")
