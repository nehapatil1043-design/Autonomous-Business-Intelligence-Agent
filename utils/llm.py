"""Optional LLM access (OpenAI). Everything in the project works without a key: callers must handle `None`."""
from __future__ import annotations
import json
from utils.config import OPENAI_API_KEY, OPENAI_MODEL
from utils.logger import get_logger
log = get_logger("llm")

def llm_available() -> bool: return bool(OPENAI_API_KEY)

def chat(system: str, user: str, json_mode: bool = False, temperature: float = 0.0) -> str | None:
    if not llm_available(): return None
    try:
        from openai import OpenAI
        r = OpenAI(api_key=OPENAI_API_KEY).chat.completions.create(model=OPENAI_MODEL, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], **({"response_format": {"type": "json_object"}} if json_mode else {}))
        return r.choices[0].message.content
    except Exception as e:
        log.warning("LLM call failed: %s", e); return None

def chat_json(system: str, user: str) -> dict | None:
    txt = chat(system, user, json_mode=True)
    try: return json.loads(txt) if txt else None
    except json.JSONDecodeError: return None
