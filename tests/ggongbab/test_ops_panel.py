# -*- coding: utf-8 -*-
"""The review panel's results in the ops agent (scripts/ggongbab/ops_panel.py). Fakes only."""
from __future__ import annotations

import io
import json
import os
import subprocess
from datetime import datetime

import pytest

from ggongbab import ops_agent as oa
from ggongbab import ops_panel as op
from ggongbab.config import KST
from ggongbab.instagram import telegram_review as tr

NOW = datetime(2026, 12, 24, 3, 0, tzinfo=KST).timestamp()
AT = "2026-12-24T02:09:16+0900"


def thread(finding, title, verdict="accept", shot="data/panel/shots/index-iphone.webp"):
    return {"id": finding, "title": title, "verdict": verdict, "page": "index.html", "shot": shot,
            "fix": f"{title} 고치기", "decision": "판정", "severity": 2}


class Bot:
    def __init__(self, refuse_photos=False):
        self.said, self.asked, self.refuse = [], [], refuse_photos

    def say(self, text):
        self.said.append(text)

    def ask_panel(self, text, key, image=None):
        if image and self.refuse:
            raise RuntimeError("TELEGRAM_REJECTED")
        self.asked.append((key, text, image))
        return 1


@pytest.fixture
def setup(tmp_path):
    local = tmp_path / ".local"
    (local / "panel-auto").mkdir(parents=True)
    (local / "ops-agent.json").write_text(json.dumps({"enabled": True}))
    box = {"review": {"run": {"at": AT}, "overall": "총평", "threads": [
        thread("g1", "빈 상자"), thread("g2", "홈 순서"), thread("g6", "이름 겹침"), thread("g7", "취향", "reject")]}}

    def run(argv, capture_output=True, text=True, timeout=None, cwd=None):
        out = "" if text else b""
        if "show" in argv:
            if argv[-1].endswith("latest.json"):
                out = json.dumps(box["review"], ensure_ascii=False)
            else:
                from PIL import Image
                buffer = io.BytesIO()
                Image.new("RGB", (20, 40)).save(buffer, "WEBP")
                out = buffer.getvalue()
        return subprocess.CompletedProcess(argv, 0, out, "")

    def report(skipped=("g2", "g6"), when=NOW - 60):
        path = local / op.REPORT
        path.write_text(json.dumps({"result": "```json\n" + json.dumps(
            {"fixed": [{"id": "g1", "what": "고쳤어요"}],
             "skipped": [{"id": s, "why": "주인이 정해야 해요"} for s in skipped]}, ensure_ascii=False) + "\n```"}))
        os.utime(path, (when, when))

    def agent(reply=None, bot=None):
        seen, bot = [], bot or Bot()

        def ask(content):
            seen.append(content[0]["text"])
            return reply or oa.Answer(reply="답", actions=[], for_next_session="")
        a = oa.Agent(tmp_path, bot=bot, ask=ask, now=lambda: NOW, run=run)
        return a, bot, seen
    report()
    oa.set_enabled(tmp_path, True, NOW)
    return tmp_path, box, report, agent


def tap(root, key, action):
    oa.record_answer(root / ".local", action, key, NOW)


def test_findings_left_for_the_owner_are_asked_once_with_a_picture_and_no_model_call(setup):
    root, _, _, build = setup
    agent, bot, seen = build()
    agent.cycle()
    assert [k for k, _, _ in bot.asked] == [op.item_id(AT, "g2"), op.item_id(AT, "g6")] and seen == []
    key, text, image = bot.asked[0]
    assert "홈 순서" in text and "주인이 정해야 해요" in text and image[0] == "image/jpeg" and image[1][:2] == b"\xff\xd8"
    build()[0].cycle()
    again, bot2, _ = build()
    again.cycle()
    assert bot2.asked == []


def test_a_refused_picture_still_sends_the_question(setup):
    agent, bot, _ = setup[3](bot=Bot(refuse_photos=True))
    agent.cycle()
    assert len(bot.asked) == 2 and all(image is None for _, _, image in bot.asked)


def test_an_older_report_is_not_read_as_this_reviews(setup):
    root, _, report, build = setup
    report(when=datetime(2026, 12, 23, tzinfo=KST).timestamp())
    agent, bot, _ = build()
    agent.cycle()
    assert bot.asked == [] and agent.panel.items() == {}


def test_what_should_i_decide_gets_the_open_findings_even_when_the_model_forgets(setup):
    root, _, _, build = setup
    build()[0].cycle()
    tr.keep_note(root / ".local", "내가 뭘 결정하면 되는거야", NOW)
    agent, bot, seen = build()
    agent.cycle()
    assert "WAITING FOR THE OWNER'S CHOICE" in seen[0] and "findings waiting for the owner's choice: 2" in seen[0]
    assert "fixed automatically: 고쳤어요" in seen[0] and "rejected by the panel" in seen[0]
    assert len(bot.asked) == 2


def test_the_model_can_ask_for_the_buttons_and_an_unrelated_message_does_not(setup):
    root, _, _, build = setup
    build()[0].cycle()
    tr.keep_note(root / ".local", "고마워", NOW)
    agent, bot, _ = build()
    agent.cycle()
    assert bot.asked == []
    tr.keep_note(root / ".local", "나 할 거 있어?", NOW)
    reply = oa.Answer(reply="두 가지예요", for_next_session="",
                      actions=[oa.Action(do="panel_choices", unit=None, days=None, why="-")])
    agent, bot, _ = build(reply)
    agent.cycle()
    assert len(bot.asked) == 2 and "단추와 함께" in bot.said[0]


def test_a_tap_is_recorded_can_be_changed_and_ends_when_carried_out(setup, capsys):
    root, _, _, build = setup
    build()[0].cycle()
    g2, g6 = op.item_id(AT, "g2"), op.item_id(AT, "g6")
    tap(root, g2, "no")
    agent, bot, seen = build()
    agent.cycle()
    assert "지금 그대로 두기" in bot.said[0] and "1개 남았어요" in bot.said[0] and seen == []
    tap(root, g6, "see")
    tap(root, g2, "ok")
    agent, bot, _ = build()
    agent.cycle()
    assert "비교 사진" in bot.said[0] and "더 고르실 것은 없어요" in bot.said[0]
    items = agent.panel.items()
    assert (items[g2]["choice"], items[g6]["choice"]) == ("ok", "see")
    assert oa.panel_done(root, g2) == 0 and oa.panel_done(root, "000000000000") == 1
    capsys.readouterr()
    oa.status(root)
    shown = capsys.readouterr().out
    assert g6 in shown and g2 not in shown
    tap(root, g2, "no")
    oa.record_answer(root / ".local", "no", g2, NOW + 1)
    agent, bot, _ = build()
    agent.cycle()
    assert "이미 처리가 끝났어요" in bot.said[0] and agent.panel.items()[g2]["choice"] == "ok"


def test_a_broken_review_never_stops_the_owners_message(setup):
    root, box, _, build = setup
    box["review"] = {"threads": "x"}
    tr.keep_note(root / ".local", "포털 어때", NOW)
    agent, bot, seen = build()
    agent.cycle()
    assert bot.said == ["🤖 자동 점검\n답"] and bot.asked == []


def test_nothing_is_asked_while_the_agent_is_off(setup):
    root, _, _, build = setup
    oa.set_enabled(root, False, NOW)
    agent, bot, _ = build()
    agent.cycle()
    assert bot.asked == []


def test_a_screenshot_path_outside_the_panel_folder_is_never_read(setup):
    agent, _, _ = setup[3]()
    assert agent.panel.shot("../../.env") is None and agent.panel.shot("data/panel/shots/../x.webp") is None


def test_the_buttons_come_back_from_the_owners_chat_only():
    sent = []
    bot = tr.Bot("x", "42")
    bot._question = lambda text, markup, image: sent.append(markup) or 1
    key = op.item_id(AT, "g2")
    bot.ask_panel("질문", key)
    data = [b["callback_data"] for row in sent[0]["inline_keyboard"] for b in row]
    assert data == [f"agent:ok:{key}", f"agent:no:{key}", f"agent:see:{key}"]

    def cb(value, chat):
        return {"callback_query": {"id": "c", "data": value, "from": {"id": chat}, "message": {"chat": {"id": chat}}}}
    assert bot.events([cb(d, 42) for d in data] + [cb(data[0], 7)]) == [("agent", a, key, "c") for a in ("ok", "no", "see")]
