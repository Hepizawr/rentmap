import logging

from . import rules

log = logging.getLogger(__name__)


def parse(text: str, settings: dict):
    city = settings.get("city") or ""
    country = settings.get("country_code") or ""
    if settings.get("parser") == "llm":
        from . import llm
        try:
            return llm.parse_post(text, city, settings)
        except Exception as e:
            log.warning("LLM parser failed (%s), used rules instead", e)
    return rules.parse_post(text, city, country, settings.get("languages") or "auto")
