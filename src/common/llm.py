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


def ask_llm(prompt, system="", fake_reply="(offline placeholder reply)", disable_thinking=False):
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
    cache_parts = [model, system, prompt]
    if disable_thinking:
        cache_parts.append({"thinking": "disabled"})
    key = hashlib.sha256(json.dumps(cache_parts).encode("utf-8")).hexdigest()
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
    if disable_thinking:
        # Structured classification needs text within the team's small output budget.
        request["thinking"] = {"type": "disabled"}
    response = client.messages.create(**request)
    CACHE_FOLDER.mkdir(parents=True, exist_ok=True)
    # Meter received responses before parsing, including failures with no text block.
    with open(USAGE_FILE, "a", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow([datetime.now().isoformat(timespec="seconds"), model,
                                   response.usage.input_tokens, response.usage.output_tokens])
    reply = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
    if not reply:
        raise ValueError("The model returned no text answer; token usage was recorded")
    cache_file.write_text(json.dumps({"prompt": prompt, "reply": reply}), encoding="utf-8")
    return reply


if __name__ == "__main__":
    # Quick check of your setup:  uv run python -m src.common.llm
    print("mode:", get_mode())
    print("reply:", ask_llm("Reply with the single word: ready"))
