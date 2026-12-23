#!/usr/bin/env python3
"""Check that the AI providers are set up, and say what is wrong if not.

    python tools/check_ai.py

For each provider with a key it does two things:
  1. asks the provider which models the key can use (free, quick);
  2. sends one short request to the model the tools will call.
Step 1 tells a network problem apart from a model or billing problem.
Keys are never printed. Step 2 costs a fraction of a cent.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_assist  # noqa: E402

LIST = {
    "openai": ("https://api.openai.com/v1/models", lambda k: {"Authorization": f"Bearer {k}"},
               lambda d: [m["id"] for m in d.get("data", [])]),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
               lambda k: {"x-goog-api-key": k},
               lambda d: [m["name"].split("/")[-1] for m in d.get("models", [])
                          if "generateContent" in m.get("supportedGenerationMethods", ["generateContent"])]),
    "nvidia": ("https://integrate.api.nvidia.com/v1/models", lambda k: {"Authorization": f"Bearer {k}"},
               lambda d: [m["id"] for m in d.get("data", [])]),
    "tokenharbor": ("https://tokenharbor.ai/v1/models", lambda k: {"Authorization": f"Bearer {k}"},
                    lambda d: [m["id"] for m in d.get("data", [])]),
    "claude": ("https://api.anthropic.com/v1/models", lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01"},
               lambda d: [m["id"] for m in d.get("data", [])]),
}
FAMILY = {"openai": "gpt", "gemini": "gemini", "claude": "claude", "nvidia": "nemotron", "tokenharbor": ""}


def list_models(name, timeout=20):
    """Return (model names, None) or (None, reason)."""
    url, headers, pick = LIST[name]
    url = os.environ.get(f"PM_{name.upper()}_LIST_URL", "").strip() or url
    key = os.environ[ai_assist.PROVIDERS[name]["key_env"]].strip()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers(key)), timeout=timeout) as resp:
            return sorted(pick(json.loads(resp.read().decode("utf-8")))), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:160]}"
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return None, f"no answer ({e})"
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, "the reply could not be read"


def advice(name, error, models, model):
    text = error.lower()
    if "no model chosen" in text:
        return f"Pick a model from the list above and add PM_{name.upper()}_MODEL=that-name to .env."
    if "http 402" in text or "wallet" in text or "no active plan" in text or "balance" in text:
        return ("The key is accepted, but this account cannot pay for the model chosen. Add balance or a plan, or set "
                f"PM_{name.upper()}_MODEL in .env to a model that is free on your account (several names, separated "
                "by commas, are tried in order).")
    if "credit" in text or "quota" in text or "billing" in text or "insufficient" in text:
        return "The key is accepted but the account has no API credit. Add credit or billing for the API, then retry."
    if "401" in text or "403" in text or "api key" in text or "permission" in text:
        return "The key was refused. Check it was pasted whole, with no spaces or quotes, and is still active."
    if any(code in text for code in ("http 503", "http 500", "http 502", "http 504", "http 529")) \
            or "high demand" in text or "overloaded" in text or "unavailable" in text:
        gone = "404" in text or "no longer available" in text or "not found" in text
        extra = (" Some models in your list are also not available to this key (see the 404 messages above); "
                 "replace them.") if gone else ""
        return ("The key and the connection are fine, but a model was busy on the provider's side and no other "
                f"model in your list answered.{extra} Retry in a few minutes, or set PM_{name.upper()}_MODEL in "
                ".env to models listed above.")
    if "404" in text or "not found" in text or (models is not None and model not in models):
        return f"Model {model} is not available to this key. Set PM_{name.upper()}_MODEL in .env to one listed above."
    if "timed out" in text or "no answer" in text or "could not reach" in text:
        if models is None:
            return ("This computer could not get an answer from the provider at all. Try another network "
                    "(for example a phone hotspot) or check VPN, proxy, firewall and antivirus settings.")
        return ("The provider is reachable but this model did not answer in time. "
                f"Set PM_{name.upper()}_MODEL in .env to another model listed above and retry.")
    return "See the message above."


def main():
    ai_assist.utf8_stdout()
    ai_assist.load_env()
    with_key = working = 0
    for name, cfg in ai_assist.PROVIDERS.items():
        if not ai_assist.has_key(name):
            print(f"{name}: no key ({cfg['key_env']} is not set in .env)\n")
            continue
        with_key += 1
        chain = ai_assist.models_for(name)
        model = chain[0] if chain else "(none chosen)"
        print(f"{name}: key found, models in order: {', '.join(chain) or 'none chosen yet'}")
        started = time.time()
        models, problem = list_models(name)
        if models is None:
            print(f"  1. list models: FAILED after {time.time() - started:.0f}s: {problem}")
        else:
            family = [m for m in models if FAMILY[name] in m]
            shown = ", ".join(family[:12]) + (" ..." if len(family) > 12 else "")
            missing = [m for m in chain if m not in models]
            listed = "all of yours are on the list" if not missing else "NOT on the list: " + ", ".join(missing)
            print(f"  1. list models: ok in {time.time() - started:.0f}s, {len(models)} models; {listed}")
            print(f"     available: {shown or 'none'}")
        started = time.time()
        try:
            reply = ai_assist.draft(name, "Reply with the single word OK.", max_tokens=20, timeout=60)
        except ai_assist.AIError as e:
            print(f"  2. test request: FAILED after {time.time() - started:.0f}s: {' '.join(str(e).split())}")
            print(f"  What to do: {advice(name, str(e), models, model)}\n")
            continue
        working += 1
        used = ai_assist.last_used.get(name, model)
        note = "" if used == model else f" (fell back from {model})"
        print(f"  2. test request: ok in {time.time() - started:.0f}s, answered by {used}{note}: {reply[:40]!r}\n")
    print(f"{working} of {with_key} provider(s) with a key are working.")
    if not with_key:
        print("Copy .env.example to .env, add at least one key, and run this again.")
    return 0 if working else 1


if __name__ == "__main__":
    sys.exit(main())
