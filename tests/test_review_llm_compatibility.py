"""Regression coverage for thinking blocks and metering. No real API calls."""
import csv
import sys
from types import SimpleNamespace

import pytest

from src.common import llm


def setup_client(monkeypatch,tmp_path,content):
    calls=[]
    def create(**request):
        calls.append(request)
        return SimpleNamespace(content=content,usage=SimpleNamespace(input_tokens=100,output_tokens=20))
    client=SimpleNamespace(messages=SimpleNamespace(create=create))
    monkeypatch.setitem(sys.modules,"anthropic",SimpleNamespace(Anthropic=lambda:client))
    monkeypatch.setenv("AIRBNB360_LLM_MODE","live")
    monkeypatch.setattr(llm,"CACHE_FOLDER",tmp_path/"cache")
    monkeypatch.setattr(llm,"USAGE_FILE",tmp_path/"usage.csv")
    return calls


def test_thinking_before_text_is_parsed_and_cached(monkeypatch,tmp_path):
    blocks=[SimpleNamespace(type="thinking",thinking="private"),SimpleNamespace(type="text",text="[]")]
    calls=setup_client(monkeypatch,tmp_path,blocks)
    assert llm.ask_llm("classify",disable_thinking=True)=="[]"
    assert calls[0]["thinking"]=={"type":"disabled"}
    assert llm.ask_llm("classify",disable_thinking=True)=="[]"
    assert len(calls)==1
    assert list(csv.reader(llm.USAGE_FILE.open()))[0][2:]==["100","20"]


def test_no_text_response_is_still_metered(monkeypatch,tmp_path):
    setup_client(monkeypatch,tmp_path,[SimpleNamespace(type="thinking",thinking="private")])
    with pytest.raises(ValueError,match="no text"):
        llm.ask_llm("classify")
    assert llm.USAGE_FILE.exists()


def test_thinking_options_have_separate_cache_entries(monkeypatch,tmp_path):
    calls=setup_client(monkeypatch,tmp_path,[SimpleNamespace(type="text",text="ok")])
    llm.ask_llm("same")
    llm.ask_llm("same",disable_thinking=True)
    assert len(calls)==2
