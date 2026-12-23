"""Optional AI layer shared by every tool in this folder.

OFF by default: no tool calls an AI model unless you pass --ai.

    --ai gemini            use one provider (gemini, openai, nvidia, tokenharbor or claude)
    --ai gemini,nvidia     use two or more and cross-check them
    --ai all               every provider that has a key set

How the tools use AI, and what keeps it honest:

1. Code does the arithmetic. Dates, sums, scores, capacity and forecasts are
   always calculated by the tool. A model is never asked for a number.
2. AI reads free text. It is asked to return JSON, and each item must carry
   a word-for-word quote from the source. The tool checks the quote is
   really in the source (see `grounded`) and drops any item where it is not.
3. AI drafts prose. Every figure in a draft is compared with the figures in
   the tool's own report (see `numbers_not_in`); anything else is flagged.
4. With two providers, an item found by both is marked as confirmed.

Keys are read from the environment or from a `.env` file in the repository
root (see `.env.example`). The `.env` file is ignored by git. Keys are
never printed. Standard library only (urllib): nothing to install.

If a model is busy, rate-limited or not available, the next model in the
provider's list is tried automatically (see `models_for`).

Check the setup with:  python tools/check_ai.py
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

PROVIDERS = {
    "claude": {
        "key_env": "ANTHROPIC_API_KEY",
        "url": "https://api.anthropic.com/v1/messages",
        "model": "claude-haiku-5-5",
    },
    "openai": {
        "key_env": "OPENAI_API_KEY",
        "url": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-6.2-sol",
    },
    "gemini": {
        "key_env": "GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        "model": "gemini-3.5-flash",
        # Tried in order when the model before it is busy, rate-limited or not available.
        "fallbacks": ["gemini-3.5-flash-lite", "gemini-3-flash-preview"],
    },
    # The two below speak the same request format as OpenAI ("style": "openai").
    "nvidia": {
        "key_env": "NVIDIA_API_KEY",
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "model": "nvidia/nemotron-3-ultra-550b-a55b",
        "fallbacks": ["nvidia/nemotron-3.5-lightning-30b-a3b"],
        "style": "openai",
    },
    "tokenharbor": {
        "key_env": "TOKENHARBOR_API_KEY",
        "url": "https://tokenharbor.ai/v1/chat/completions",
        "model": None,          # a gateway to many models: choose one with PM_TOKENHARBOR_MODEL
        "style": "openai",
    },
}

SYSTEM = (
    "You assist a project manager. Use only the facts you are given. "
    "Never invent names, dates, numbers, owners or commitments. "
    "Write plainly and briefly, with no preamble."
)
JSON_RULES = (
    "\n\nReply with one JSON object only: no prose before or after it and no code fence. "
    "Every \"quote\" must be copied word for word from the source text."
)
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_env_loaded = False


class AIError(Exception):
    """Raised when an AI call cannot be completed."""


# ---------------------------------------------------------------- setup

def load_env(path=None):
    """Read KEY=VALUE lines from .env into the environment. Existing variables win."""
    global _env_loaded
    if path is None:
        if _env_loaded:
            return
        _env_loaded = True
        path = os.path.join(REPO_ROOT, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if key and value and not os.environ.get(key):
                os.environ[key] = value


def has_key(provider):
    load_env()
    return bool(os.environ.get(PROVIDERS[provider]["key_env"], "").strip())


def models_for(provider):
    """Models to try, in order. PM_<PROVIDER>_MODEL may hold one name or a comma-separated list."""
    chosen = (os.environ.get(f"PM_{provider.upper()}_MODEL", "").strip()
              or os.environ.get("PM_AI_MODEL", "").strip())
    if chosen:
        names = [m.strip() for m in chosen.split(",") if m.strip()]
    else:
        names = [PROVIDERS[provider]["model"]] + PROVIDERS[provider].get("fallbacks", [])
    return list(dict.fromkeys(n for n in names if n))


def model_config(provider, max_tokens=1500):
    """What decides which model answers and how it is asked. No key or other secret is included.

    A change to any of this can change the answers without any change to the code, so an
    evaluation records it and an approval depends on it.
    """
    load_env()
    cfg = PROVIDERS[provider]
    url = (os.environ.get(f"PM_{provider.upper()}_URL", "").strip()
           or os.environ.get("PM_AI_BASE_URL", "").strip() or cfg["url"])
    return {"provider": provider, "models": models_for(provider), "endpoint": url.split("?")[0], "style": style_of(provider),
            "max_tokens": max_tokens, "temperature": "provider default (not set by this app)",
            "instructions": hashlib.sha256((SYSTEM + JSON_RULES).encode("utf-8")).hexdigest()[:12]}


def style_of(provider):
    """Which request format the provider speaks: claude, openai or gemini."""
    return PROVIDERS[provider].get("style", provider)


def model_for(provider):
    models = models_for(provider)
    return models[0] if models else None


last_used = {}      # provider -> the model that answered most recently
last_usage = {}     # provider -> {"input": tokens, "output": tokens} for the latest reply, where the provider reports it


def _usage(payload):
    """Token counts as the provider reports them, or None when it does not."""
    try:
        u = payload.get("usage") or payload.get("usageMetadata") or {}
        pairs = (("prompt_tokens", "completion_tokens"), ("input_tokens", "output_tokens"),
                 ("promptTokenCount", "candidatesTokenCount"))
        for a, b in pairs:
            if a in u:
                return {"input": int(u[a]), "output": int(u.get(b, 0))}
    except (AttributeError, TypeError, ValueError):
        pass
    return None


def providers_arg(value):
    """Turn 'openai,gemini' or 'all' into a list of provider names."""
    names = [v.strip().lower() for v in value.split(",") if v.strip()]
    if names == ["all"]:
        names = [p for p in PROVIDERS if has_key(p)]
        if not names:
            raise SystemExit("--ai all: no API key is set. See .env.example.")
    unknown = [n for n in names if n not in PROVIDERS]
    if unknown or not names:
        raise SystemExit(f"--ai: choose from {', '.join(PROVIDERS)}, a comma-separated list, or all")
    return list(dict.fromkeys(names))


def add_argument(parser):
    parser.add_argument(
        "--ai", type=providers_arg, default=None, metavar="PROVIDERS",
        help="optional AI: gemini, openai, nvidia, tokenharbor or claude; "
             "a comma-separated list to cross-check; or all")


def as_list(providers):
    if not providers:
        return []
    return [providers] if isinstance(providers, str) else list(providers)


# ---------------------------------------------------------------- calls

def _request(provider, prompt, max_tokens, model):
    load_env()
    cfg = PROVIDERS[provider]
    key = os.environ.get(cfg["key_env"], "").strip()
    if not key:
        raise AIError(f"{cfg['key_env']} is not set")
    url = (os.environ.get(f"PM_{provider.upper()}_URL", "").strip()
           or os.environ.get("PM_AI_BASE_URL", "").strip() or cfg["url"]).replace("{model}", model)
    style = style_of(provider)
    if style == "claude":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        body = {"model": model, "max_tokens": max_tokens, "system": SYSTEM,
                "messages": [{"role": "user", "content": prompt}]}
    elif style == "openai":
        headers = {"Authorization": f"Bearer {key}"}
        body = {"model": model,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": prompt}]}
    else:
        headers = {"x-goog-api-key": key}
        body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    headers["content-type"] = "application/json"
    return urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                  headers=headers, method="POST")


def _parse(provider, payload):
    provider = style_of(provider)
    if provider == "claude":
        parts = [p.get("text", "") for p in payload.get("content", []) if p.get("type") == "text"]
        return "".join(parts).strip()
    if provider == "openai":
        return (payload["choices"][0]["message"].get("content") or "").strip()
    parts = payload["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


RETRY_STATUS = {500, 502, 503, 504, 529}     # the provider is busy or briefly down: worth another try
NEXT_MODEL_STATUS = RETRY_STATUS | {402, 404, 429}  # busy, not paid for, missing or over its limit: try the next
QUICK_TIMEOUT = 30   # seconds to wait for a model that has a fallback behind it
ATTEMPTS = 3


def _wait(attempt):
    """Seconds to pause before the next attempt: 3, then 6 (PM_AI_RETRY_WAIT changes the base)."""
    try:
        base = float(os.environ.get("PM_AI_RETRY_WAIT", "3"))
    except ValueError:
        base = 3.0
    return base * attempt


class _TryNextModel(Exception):
    """This model could not answer, but another model might."""


def _ask(provider, prompt, max_tokens, timeout, model, attempts):
    for attempt in range(1, attempts + 1):
        req = _request(provider, prompt, max_tokens, model)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = " ".join(e.read().decode("utf-8", "replace").split())[:300]
            message = f"{provider} ({model}) returned HTTP {e.code}: {detail}"
            if e.code in RETRY_STATUS and attempt < attempts:
                time.sleep(_wait(attempt))
                continue
            if e.code in NEXT_MODEL_STATUS:
                raise _TryNextModel(message) from e
            raise AIError(message) from e           # refused key, bad request: no model will fix it
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt < attempts:
                time.sleep(_wait(attempt))
                continue
            raise _TryNextModel(f"could not reach {provider} ({model}): {e}") from e
        except json.JSONDecodeError as e:
            raise AIError(f"{provider} sent a reply that is not JSON") from e
        try:
            text = _parse(provider, payload)
        except (KeyError, IndexError, TypeError, AttributeError) as e:
            raise AIError(f"unexpected reply shape from {provider}") from e
        if not text:
            raise _TryNextModel(f"{provider} ({model}) returned an empty reply")
        last_usage[provider] = _usage(payload)
        return text


def draft(provider, prompt, max_tokens=1500, timeout=90):
    """Return the model's text, or raise AIError.

    Each model is retried when the provider is busy (HTTP 503 and similar)
    or does not answer. If it still fails, or is missing or over its rate
    limit, the next model in the list is tried (see `models_for`). A refused
    key is not retried, because neither waiting nor another model fixes it.
    """
    models = models_for(provider)
    if not models:
        raise AIError(f"no model chosen for {provider}: set PM_{provider.upper()}_MODEL in .env "
                      "(python tools/check_ai.py lists the names your key can use)")
    problems = []
    for position, model in enumerate(models):
        is_last = position == len(models) - 1
        try:
            # A model with a fallback behind it gets less patience, so a busy one costs seconds, not minutes.
            text = _ask(provider, prompt, max_tokens, timeout if is_last else min(timeout, QUICK_TIMEOUT),
                        model, ATTEMPTS if is_last else 2)
        except _TryNextModel as e:
            problems.append(str(e))
            continue
        last_used[provider] = model
        if position:
            print(f"[ai] {provider}: {', '.join(models[:position])} did not answer; used {model}", file=sys.stderr)
        return text
    raise AIError(" | ".join(problems))


def parse_json(text):
    """Pull the JSON object out of a model reply, tolerating code fences and stray prose."""
    text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise AIError("the reply holds no JSON object")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise AIError(f"the reply is not valid JSON ({e.msg})") from e
    if not isinstance(data, dict):
        raise AIError("the reply is not a JSON object")
    return data


def extract(provider, prompt):
    """Ask for JSON and return it as a dict, or raise AIError."""
    return parse_json(draft(provider, prompt + JSON_RULES))


def collect(providers, prompt):
    """Ask every provider for JSON. Returns {provider: dict}; failures are reported and skipped."""
    out = {}
    for p in as_list(providers):
        try:
            out[p] = extract(p, prompt)
        except AIError as e:
            print(f"[ai] {p} skipped: {e}", file=sys.stderr)
    return out


# ---------------------------------------------------------------- checks

_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212"), "-")
_DASHES.update({0xA0: " ", 0x202F: " ", 0x2009: " "})


def plain(text):
    """Typographic variants made plain: curly quotes, non-breaking hyphens and spaces, long dashes."""
    return (text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
            .translate(_DASHES))


def squash(text):
    """Lower-case, make typography plain and collapse spaces and markup, for comparing text.

    Markup is removed without leaving a gap before punctuation: a source line
    "**D3 Agree thresholds (Field Service)**: blocked" must match the quote
    "D3 Agree thresholds (Field Service): blocked", which is how a careful reader copies it.
    """
    text = re.sub(r"[\s*_`>#|-]+", " ", plain(text).lower())
    text = re.sub(r"\s+([:;,.!?)\]])", r"\1", text)
    text = re.sub(r"([(\[])\s+", r"\1", text)
    return text.strip(" .\"'")


def grounded(quote, source, min_chars=8):
    """True when the quote really appears in the source text."""
    if not isinstance(quote, str):
        return False
    q = squash(quote)
    return len(q) >= min_chars and q in squash(source)


def _numbers(text):
    found = set()
    for token in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        value = token.replace(",", "")
        found.add(value.rstrip("0").rstrip(".") if "." in value else value)
    return found


def numbers_not_in(text, source):
    """Figures that appear in an AI draft but nowhere in the tool's own report."""
    return sorted(_numbers(text) - _numbers(source), key=lambda v: (len(v), v))


def as_int(value, low, high):
    """An integer within [low, high], or None if the value is not usable."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if low <= n <= high else None


def names(found_by):
    return " + ".join(found_by)


# ---------------------------------------------------------------- prose

def section(providers, title, prompt, source=None):
    """Markdown section holding an AI draft, or an empty string.

    Uses the first provider that answers. A failed call never fails the tool.
    When `source` is given, figures in the draft that are not in the source
    are listed under the draft so that they are checked before use.
    """
    for provider in as_list(providers):
        try:
            text = draft(provider, prompt)
        except AIError as e:
            print(f"[ai] {provider} skipped: {e}", file=sys.stderr)
            continue
        out = (f"\n## {title}\n\n"
               f"> AI draft ({provider}). Review and edit before sharing.\n\n{text}\n")
        if source is not None:
            stray = numbers_not_in(text, source)
            if stray:
                out += ("\n**Check before sending:** these figures are in the draft but not in the report above: "
                        + ", ".join(stray) + ".\n")
            else:
                out += "\nFigure check: every figure in this draft appears in the report above.\n"
        return out
    return ""


def utf8_stdout():
    """Windows consoles default to a legacy code page; make printing safe."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
