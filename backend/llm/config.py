import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    base: str
    key: str = field(repr=False)
    intent: str
    answer: str
    timeout: int
    tokens: int
    temperature: float


def load(path=Path(__file__).resolve().parents[2]/'.env', env=None):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.strip().partition('=')
            if sep and name.startswith("LLM_"):
                values[name.strip()] = value.strip().strip('"').strip("'")
    values.update(os.environ if env is None else env)
    get = values.get
    if get("LLM_ENABLED", "").lower() not in ("true", "1", "yes"):
        return None
    base = get("LLM_BASE_URL", "").rstrip("/")
    url = urlsplit(base)
    local = url.hostname in ("localhost", "127.0.0.1", "::1")
    if (not url.hostname or url.username is not None or url.query or url.fragment or
            not (url.scheme == "https" or local and url.scheme == "http")):
        raise ValueError("LLM_BASE_URL")
    default = get("LLM_MODEL", "")
    config = Config(base, get("LLM_API_KEY", ""), get("LLM_INTENT_MODEL") or default,
                    get("LLM_ANSWER_MODEL") or default, int(get("LLM_TIMEOUT", "20")),
                    int(get("LLM_MAX_TOKENS", "1200")), float(get("LLM_TEMPERATURE", "0.2")))
    if not config.intent or not config.answer or not (local or config.key):
        raise ValueError("LLM_MODEL / LLM_API_KEY")
    if not (1 <= config.timeout <= 120 and 1 <= config.tokens <= 16384 and 0 <= config.temperature <= 2):
        raise ValueError("LLM_TIMEOUT / LLM_MAX_TOKENS / LLM_TEMPERATURE")
    return config
