"""Minimal OpenAI-compatible chat completions adapter."""
import json
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Client:
    def __init__(self, config):
        self.config = config
        self.http = build_opener(NoRedirect())

    def complete(self, stage, instruction, payload):
        cfg = self.config
        body = {
            "model": cfg.intent if stage == "intent" else cfg.answer,
            "temperature": 0 if stage == "intent" else cfg.temperature,
            "max_tokens": min(400, cfg.tokens) if stage == "intent" else cfg.tokens,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
            ]
        }
        headers = {"Content-Type": "application/json"}
        if cfg.key:
            headers["Authorization"] = "Bearer " + cfg.key
        req = Request(cfg.base + "/chat/completions", json.dumps(body).encode(), headers)
        with self.http.open(req, timeout=cfg.timeout) as response:
            result = json.loads(response.read(1024 * 1024))
        text = result["choices"][0]["message"]["content"]
        return json.loads(text)
