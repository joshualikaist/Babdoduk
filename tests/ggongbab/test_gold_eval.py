# -*- coding: utf-8 -*-
"""The gold seed set keeps the deterministic stages honest; the AI stage never runs by accident."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import eval_ggongbab as ev  # noqa: E402
from ggongbab.models import EventExtraction, Evidence
from ggongbab.parsers.rule_parser import analyze, explicit_food_evidence
from ggongbab.parsers.validator import validate
from .conftest import make_extraction  # noqa: E402
from ggongbab.parsers.ai_parser import AIResult, AIUsage  # noqa: E402


def test_seed_samples_are_synthetic_and_sanitized():
    samples = ev.load_samples()
    assert len(samples) >= 201 and len({s["id"] for s in samples}) == len(samples)
    for s in samples:
        blob = json.dumps(s, ensure_ascii=False)
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", blob), s["id"]
        assert not re.search(r"https?://", blob), s["id"]
        assert not re.search(r"\d{6,}", re.sub(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", "", blob)), s["id"]


def test_the_seed_covers_the_owner_categories():
    kinds = {s["kind"] for s in ev.load_samples()}
    assert {"positive", "supply", "registration", "hard_negative", "eligibility", "ambiguous", "miss"} <= kinds


def test_deterministic_stages_meet_the_targets():
    report = ev.evaluate_rules(ev.load_samples())
    assert report["failed_samples"] == 0, report["mismatches"]
    assert report["prefilter"]["recall"] == 1.0, report["mismatches"]
    assert report["rule_food"]["recall"] == 1.0, report["mismatches"]
    assert report["rule_food"]["false_positives"] == 0, report["mismatches"]
    assert all(value == 1.0 for value in report["fields"].values()), (report["fields"], report["mismatches"])


def test_the_ai_stage_needs_an_explicit_budget(capsys):
    with pytest.raises(SystemExit):
        ev.main(["--ai", "luna"])
    assert "nothing was sent" in capsys.readouterr().err


class FakeExtractor:
    def __init__(self):
        self.texts = []

    def extract(self, text, images, model):
        self.texts.append(text)
        return AIResult(extraction=EventExtraction(
            is_event=True, title="t", summary=None, event_start=None, event_end=None, date_text=None,
            time_text=None, location_name=None, building=None, room=None, food_provided="unknown",
            food_type="unknown", food_description=None, organizer=None, eligibility=None,
            registration_required="unknown", registration_deadline=None, registration_url=None, confidence=0.5,
            evidence=Evidence(event_time=None, location=None, food=None, registration=None),
            needs_review=True, review_reason="fake"), model=model, usage=AIUsage(10, 5))


def test_the_ai_stage_uses_the_production_prompt_input_and_respects_the_budget():
    fake = FakeExtractor()
    report = ev.evaluate_ai(ev.load_samples(), "fake-model", 3, extractor=fake)
    assert report["calls"] == 3 and len(fake.texts) == 3
    assert all(t.startswith("SOURCE: dooray\nMAIL_DATE: ") for t in fake.texts)
    assert report["tokens"] == {"input": 30, "output": 15}
    assert report["false_publications"] == 0


EDGE_CASES = [s for s in ev.load_samples() if s.get("provenance") == "synthetic"]


@pytest.mark.parametrize("sample", EDGE_CASES, ids=lambda s: s["id"])
def test_each_edge_case_stays_fixed(sample):
    assert ev.evaluate_rules([sample])["mismatches"] == []


@pytest.mark.parametrize("sample", [s for s in EDGE_CASES if s["expect"]["food"] != "true"],
                         ids=lambda s: s["id"])
def test_model_cannot_publish_a_truncated_quote_from_a_negative_sentence(sample):
    text = sample["subject"] + "\n" + sample["body"]
    # A model drops the negative suffix/context, leaving an apparently positive quote.
    quote = next((q for q in ["커피 제공", "음료 제공", "간식 제공", "식사 제공", "다과 제공",
                             "도시락 제공", "lunch will be provided", "coffee is provided", "Snacks provided"]
                  if q.lower() in text.lower()), "커피 제공")
    ai = make_extraction(event_start="2026-12-08T16:00:00+09:00", food_type="beverage",
                         evidence=Evidence(event_time="12월 8일 16:00", location="N1 201호", food=quote,
                                           registration=None))
    ref = ev.received(sample)
    cand = validate(ai, analyze(text, ref), text, source_type="dooray", reference=ref)
    assert cand.food_provided != "true" and cand.needs_review


def test_bad_extra_times_empty_expected_dates_and_unwanted_candidates_are_reported():
    sample = dict(id="bad", subject="세미나", body="12월 8일 16:00 커피 제공",
                  expect=dict(prefilter=False, food="true", times=[], dates=[], exact_times=True, exact_dates=True))
    result = ev.evaluate_rules([sample])
    assert result["failed_samples"] == 1
    assert any("unexpected prefilter" in line for line in result["mismatches"])
    for name in ["times", "dates"]:
        assert result["fields"][name] == 0.0
        assert result["field_counts"][name]["total"] == 1


@pytest.mark.parametrize("args", [[], ["--json"]])
def test_cli_exits_nonzero_on_a_mismatch_instead_of_reporting_success(monkeypatch, capsys, args):
    monkeypatch.setattr(ev, "load_samples", lambda: [dict(
        id="bad", subject="세미나", body="12월 8일 커피 제공",
        expect=dict(prefilter=True, food="unknown"))])
    assert ev.main(args) == 1
    assert "bad" in capsys.readouterr().out


def test_positive_future_provision_and_clause_scoped_negatives():
    for phrase in ["커피 제공 예정", "다과 제공 예정입니다", "식사 미제공. 커피 제공 예정입니다"]:
        assert explicit_food_evidence(phrase)
    assert explicit_food_evidence("커피 제공 여부 미정") == []
