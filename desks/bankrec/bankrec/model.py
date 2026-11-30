"""Optional local model for new-payee suggestions (off unless BANKREC_MODEL=1).

Only for a money-out line that rules, memory and words could not place. The model reads the line without the bank's
wrapping and picks one expense account role from the chart, or 'unknown'. Its answer is a suggestion with source
'model': it never codes on its own and still passes every review gate. The server is the desk's own Ollama on
127.0.0.1:11455 (scripts/ollama_up.sh) with Qwen2.5-1.5B-Instruct (Apache-2.0). No network beyond 127.0.0.1.
"""
import json
import os
import urllib.request

URL = os.environ.get("BANKREC_MODEL_URL", "http://127.0.0.1:11455/api/chat")
NAME = os.environ.get("BANKREC_MODEL_NAME", "bankrec-qwen2.5-1.5b")
_cache = {}


def enabled():
    return os.environ.get("BANKREC_MODEL") == "1" and URL.startswith("http://127.0.0.1:")


def suggest_role(text, chart):
    """Return a role from the chart's expense accounts, or None. Fails closed: any error means no suggestion."""
    choices = {a["role"]: a["name"] for a in chart.as_list()
               if a.get("role") and a.get("type") in ("expense", "cogs") and a["role"] != "ask"}
    if not text.strip() or not choices:
        return None
    if text in _cache:
        return _cache[text]
    menu = "\n".join(f"{k}: {v}" for k, v in sorted(choices.items()))
    prompt = (f"A small business paid this payee (bank line): {text}\n"
              "Which expense category fits the payee's line of business? Answer as JSON {\"category\": KEY} with one "
              "KEY from this list, or {\"category\": \"unknown\"} if the words do not say what the business does.\n" + menu)
    body = json.dumps({"model": NAME, "stream": False, "format": "json", "options": {"temperature": 0, "num_predict": 24},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    role = None
    try:
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(json.loads(r.read())["message"]["content"])
        cand = str(out.get("category", "")).strip()
        role = cand if cand in choices else None
    except Exception:
        role = None
    _cache[text] = role
    return role
