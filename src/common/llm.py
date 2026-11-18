"""The only place in the project that calls the Claude API.

Use ask_llm() for every LLM call. It has two modes:

- "fake": no network and no cost. It returns the fake_reply you pass in. Tests and CI use this.
- "live": calls the Claude API with the shared key and saves each answer in a local cache,
  so the same question is never paid for twice.

The mode is "live" when ANTHROPIC_API_KEY is set (for example in your .env file) and "fake" when it
is not. To force a mode, set the environment variable AIRBNB360_LLM_MODE to "fake" or "live".
"""
import csv
import hashlib
import json
import os
from datetime import datetime

from dotenv import load_dotenv

from src.common.config import REPO_ROOT, load_settings

load_dotenv(REPO_ROOT / ".env")  # reads ANTHROPIC_API_KEY from your local .env file, if it exists

CACHE_FOLDER = REPO_ROOT / ".cache" / "llm"       # not committed to git
USAGE_FILE = REPO_ROOT / ".cache" / "llm_usage.csv"


def get_mode():
    """Return "fake" or "live"."""
    forced = os.environ.get("AIRBNB360_LLM_MODE", "").lower()
    if forced in ["fake", "live"]:
        return forced
    return "live" if os.environ.get("ANTHROPIC_API_KEY") else "fake"


def ask_llm(prompt, system="", fake_reply="(offline placeholder reply)"):
    """Send one prompt to Claude and return the reply as text.

    prompt:     the question or task.
    system:     optional instructions that set the model's role.
    fake_reply: what to return in fake mode. Pass a realistic example so your tests are meaningful.
    """
    if get_mode() == "fake":
        return fake_reply

    settings = load_settings()["llm"]
    model = settings["model"]

    # Look for a saved answer to this exact question first.
    key = hashlib.sha256(json.dumps([model, system, prompt]).encode("utf-8")).hexdigest()
    cache_file = CACHE_FOLDER / (key + ".json")
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))["reply"]

    # Imported here so that fake mode works even where the package is not installed.
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    request = {
        "model": model,
        "max_tokens": settings["max_tokens"],
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        request["system"] = system
    response = client.messages.create(**request)
    reply = response.content[0].text

    # Save the answer and record the token use, so we can report cost per run.
    CACHE_FOLDER.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps({"prompt": prompt, "reply": reply}), encoding="utf-8")
    with open(USAGE_FILE, "a", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow([datetime.now().isoformat(timespec="seconds"), model,
                                   response.usage.input_tokens, response.usage.output_tokens])
    return reply


if __name__ == "__main__":
    # Quick check of your setup:  uv run python -m src.common.llm
    print("mode:", get_mode())
    print("reply:", ask_llm("Reply with the single word: ready"))
