"""Optional LLM parser: Ollama (local), Anthropic or an OpenAI-compatible API.
Post text is sent to the chosen provider — with Ollama it stays on your computer."""
import json
import re

import httpx

PROMPT = """You extract data from a housing-rental post in a Facebook group (any language).
Return ONLY a JSON object with these fields, no explanations:
{"is_offer": true|false,            // true only if this is an OFFER to rent out (not a search for housing, not a sale)
 "address": "street number, district" | null,
 "district": "district" | null,
 "type": "e.g. 2 rooms, 58 m²" | null,
 "total": number | null,           // full monthly amount including utilities; null if utilities are excluded and unknown
 "currency": "ISO 4217 code, e.g. EUR, USD, PLN" | null,
 "price_text": "price as written in the post" | null,
 "available_from": "date or \"immediately\"" | null,
 "note": "short: no agency, deposit, parking, etc." | null}
City: %s, country: %s.

Post:
\"\"\"
%s
\"\"\""""

DEFAULT_MODELS = {"ollama": "llama3.1", "anthropic": "claude-haiku-5-5", "openai": "gpt-4o-mini"}


class LLMError(RuntimeError):
    pass


def _extract_json(s: str) -> dict:
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        raise LLMError("the model did not return JSON")
    return json.loads(m.group(0))


def _call(settings: dict, prompt: str, client: httpx.Client) -> str:
    provider = settings.get("llm_provider") or "ollama"
    model = settings.get("llm_model") or DEFAULT_MODELS.get(provider, "")
    key = settings.get("llm_api_key") or ""
    base = (settings.get("llm_base_url") or "").rstrip("/")
    if provider == "ollama":
        r = client.post((base or "http://127.0.0.1:11434") + "/api/chat", json={
            "model": model, "stream": False, "format": "json",
            "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["message"]["content"]
    if provider == "anthropic":
        if not key:
            raise LLMError("Anthropic API key is not set")
        r = client.post((base or "https://api.anthropic.com") + "/v1/messages",
                        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                        json={"model": model, "max_tokens": 600, "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"])
    if provider == "openai":
        if not key and not base:
            raise LLMError("OpenAI API key is not set")
        r = client.post((base or "https://api.openai.com/v1") + "/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"model": model, "response_format": {"type": "json_object"},
                              "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    raise LLMError(f"unknown provider: {provider}")


def parse_post(text: str, city: str, settings: dict, client: httpx.Client = None):
    """→ dict | None (None = not an offer). Raises LLMError/httpx.HTTPError on failure."""
    own = client is None
    client = client or httpx.Client(timeout=90)
    try:
        data = _extract_json(_call(settings, PROMPT % (city, settings.get("country_code") or "unknown", text[:6000]), client))
    except (json.JSONDecodeError, KeyError) as e:
        raise LLMError(f"invalid model response: {e}")
    finally:
        if own:
            client.close()
    if not data.get("is_offer"):
        return None
    total = data.get("total")
    try:
        total = float(total) if total is not None else None
    except (TypeError, ValueError):
        total = None
    return {"address": data.get("address"), "district": data.get("district"), "type": data.get("type"),
            "total": total, "currency": (data.get("currency") or "")[:3].upper() or None, "price_text": data.get("price_text"),
            "available_from": data.get("available_from"), "note": data.get("note")}
