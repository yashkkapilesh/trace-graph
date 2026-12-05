"""Optional bring-your-own-key narrative for ``trace-graph why --llm``. Never runs by default.

What is sent: only the provenance chain that ``why`` already printed: station names, ids,
titles, the text of linked customer quotes and their file:line. Nothing else from your
files. The deterministic chain and every score stay exactly the same; the model only writes
a short plain-English paragraph, labelled as model output.
"""

from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .engine import Analysis
from .models import STAGE_LABELS, STAGES

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 60
MAX_PROMPT_CHARS = 12000

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You explain why a software feature exists, for a product manager or auditor. You get its "
    "traceability chain: customer quotes, the requirement, tickets, PRs, tests and the release. "
    "Write at most 4 plain sentences: who asked for it and in what words, what was specified, "
    "how it was built and verified, and what is missing. Use only the facts given. Mention ids. "
    "No headings, no lists, no speculation."
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def build_prompt(a: Analysis, result: dict[str, Any]) -> str:
    """The exact text that is sent. Printed by ``--llm-dry-run``."""
    parts = [f"Question: why does “{result['query']}” exist?"]
    for ln in result.get("lines", []):
        parts.append(f"\nLine {ln.id}:")
        for s in STAGES:
            ids = ln.stations[s].nodes
            if not ids:
                parts.append(f"- {STAGE_LABELS[s]}: missing")
            for i in ids:
                n = a.node(i)
                parts.append(f"- {STAGE_LABELS[s]}: {n.label}: {n.title} ({n.source})")
    if not result.get("lines") and result.get("match") is not None:
        parts.append("\nNot traced to any requirement. Connected items:")
        for s, ids in result.get("chain", {}).items():
            for i in ids:
                n = a.node(i)
                parts.append(f"- {STAGE_LABELS[s]}: {n.label}: {n.title}")
    return "\n".join(parts)[:MAX_PROMPT_CHARS]


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send the prompt; return (reply text, model used)."""
    post = transport or _http_post
    env_model = os.environ.get("TRACE_GRAPH_MODEL")
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or env_model or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 600, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text.strip(), model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or env_model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, TRACE_GRAPH_MODEL or OPENAI_MODEL for the openai provider")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return str(resp["choices"][0]["message"]["content"]).strip(), model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or env_model or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, TRACE_GRAPH_MODEL or OLLAMA_MODEL for the ollama provider")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return str(resp["message"]["content"]).strip(), model
    raise LLMError(f"unknown provider: {provider}")


def narrate(a: Analysis, result: dict[str, Any], provider: str | None = None,
            model: str | None = None, transport: Transport | None = None,
            notify: Callable[[str], None] | None = None) -> str:
    """Add a labelled model-written paragraph to a ``why`` result. Returns the paragraph."""
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    if result.get("match") is None:
        return ""
    prompt = build_prompt(a, result)
    if notify:
        notify(f"trace-graph: sending the provenance chain ({len(prompt)} characters: ids, "
               f"titles, quote text, file:line) to {provider}. Nothing else is sent.")
    text, used = request(provider, model, prompt, transport)
    paragraph = " ".join(text.split())[:1500]
    result["narrative"] = f"Model summary ({provider}, {used}): {paragraph}"
    return paragraph
