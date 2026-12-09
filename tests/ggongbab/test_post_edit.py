# -*- coding: utf-8 -*-
"""The owner's photo posts from Telegram (scripts/postedit/, docs/POST_EDIT.md): synthetic photos and a fake
bot and model only."""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image

from postedit import jobs as J
from postedit import run as R
from postedit.render import H, W, render


def jpeg(color=(90, 120, 150), size=(800, 1000)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


class FakeBot:
    chat_id = "42"

    def __init__(self):
        self.calls, self.said, self.next = [], [], 500

    def _call(self, method, payload, files=None):
        self.calls.append((method, payload, sorted(files or {})))
        if method == "sendMediaGroup":
            out = [{"message_id": self.next + i} for i in range(len(payload["media"]))]
            self.next += len(out)
            return out
        self.next += 1
        return {"message_id": self.next - 1}

    def say(self, text):
        self.said.append(text)


def new_job(tmp_path, n=3, text="학교 가는데 버스를 또 잘못탐\n\n오늘은 떡볶이 나눔"):
    started = []
    jobs = J.Jobs(tmp_path / ".local", now=lambda: 1_765_000_000, start=lambda job, revise="": started.append((job, revise)))
    assert jobs.take_photo(jpeg(), "편집: " + text, "g1", 10) == "started"
    for i in range(1, n):
        assert jobs.take_photo(jpeg((200, 50, 50)), "", "g1", 10 + i) == "added"
    return jobs, started[0][0], started


def test_the_post_keeps_the_photo_and_puts_plain_boxes_where_asked(tmp_path):
    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg((30, 30, 30), (1600, 900)))
    out = render(photo, ["킹받네 진짜!!", "아니 이게 말이 돼?!" * 4], "white", 0.3, tmp_path / "o.jpg")
    img = Image.open(out)
    assert img.size == (W, H)
    column = [img.getpixel((W // 2, y)) for y in range(H)]
    white = [y for y, px in enumerate(column) if min(px) > 240]
    assert white and min(white) < H * 0.3 < max(white) and max(white) < H * 0.6
    assert min(img.getpixel((5, 5))) < 60                    # the photo itself, not a background


def test_emoji_and_a_long_word_do_not_break_the_drawing(tmp_path):
    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg())
    render(photo, ["🔥🔥 대박 ❤️", "가" * 60], "black", 0.62, tmp_path / "o.jpg")
    from postedit.render import clean
    assert clean("🔥 대박 ❤️!") == "대박 !"


def test_an_edit_caption_opens_a_job_and_its_album_joins_it(tmp_path):
    jobs, job, started = new_job(tmp_path)
    assert len(started) == 1 and started[0][1] == ""
    assert [p.name for p in J.Jobs.photos(job)] == ["000000000010.jpg", "000000000011.jpg", "000000000012.jpg"]
    assert J.read_job(job)["text"].startswith("학교 가는데")
    assert oct((job / "000000000010.jpg").stat().st_mode)[-3:] == "600"
    assert not jobs.wants("그냥 사진", "other") and not jobs.wants("", "")
    assert jobs.take_photo(jpeg(), "", "other", 99) == ""


def test_a_reply_or_an_edit_text_asks_for_a_change_of_the_right_job(tmp_path):
    jobs, job, started = new_job(tmp_path)
    assert not jobs.take_text("2번 글씨 위로", 777)          # not a reply to a result
    data = J.read_job(job)
    data.update(state="done", replies=[500, 501, 502])
    J.write_job(job, data)
    assert jobs.take_text("2번 글씨 위로", 501)
    assert jobs.take_text("편집 전부 검은 상자로", None)
    assert [r for _, r in started[1:]] == ["2번 글씨 위로", "전부 검은 상자로"]
    assert not jobs.take_text("편집", None)


def test_only_the_newest_jobs_are_kept(tmp_path):
    clock = [1_765_000_000]
    jobs = J.Jobs(tmp_path / ".local", now=lambda: clock[0], start=lambda job, revise="": None)
    for i in range(J.KEEP + 3):
        clock[0] += 1
        jobs.take_photo(jpeg(), "편집", f"g{i}", i)
    assert len(jobs.jobs()) == J.KEEP


def test_the_model_plan_is_checked_before_drawing():
    plan = R.checked({"pages": [{"photo": 2, "blocks": ["a", "", "b", "c", "d"], "style": "pink", "at": 3},
                                {"photo": 9, "blocks": ["x"]}, "junk"], "caption": "c"}, 3)
    assert plan == {"pages": [{"photo": 2, "blocks": ["a", "b", "c"], "style": "white", "at": 0.85}], "caption": "c"}
    assert R.checked({"pages": []}, 3) is None
    assert R.first_json('생각 중... {"pages": [{"photo": 1}]} 끝') == {"pages": [{"photo": 1}]}


def test_a_new_album_is_drawn_sent_and_its_messages_remembered(tmp_path):
    _, job, _ = new_job(tmp_path)
    bot = FakeBot()
    plan = {"pages": [{"photo": 3, "blocks": ["버스 또 잘못 탐!!"], "style": "white", "at": 0.6},
                      {"photo": 1, "blocks": ["떡볶이 나눔?!"], "style": "black", "at": 0.3}], "caption": "오늘의 일기 #카이스트"}
    seen = []
    assert R.main([str(job)], bot=bot, model=lambda *a: seen.append(a) or plan, wait=lambda job: None) == 0
    assert seen[0][3] is None and seen[0][4] == ""
    assert sorted(p.name for p in (job / "out").iterdir()) == ["01.jpg", "02.jpg"]
    assert [c[0] for c in bot.calls] == ["sendMediaGroup", "sendMessage"]
    assert "오늘의 일기" in bot.calls[1][1]["text"]
    data = J.read_job(job)
    assert data["state"] == "done" and data["plan"]["pages"][0]["photo"] == 3 and data["replies"] == [500, 501, 502]


def test_without_the_model_the_owners_words_are_used_as_they_are(tmp_path):
    _, job, _ = new_job(tmp_path, n=2, text="하나\n\n둘\n\n셋")
    bot = FakeBot()
    assert R.main([str(job)], bot=bot, model=lambda *a: None, wait=lambda job: None) == 0
    pages = J.read_job(job)["plan"]["pages"]
    assert [p["blocks"] for p in pages] == [["하나"], ["둘\n셋"]]


def test_a_change_starts_from_the_last_plan_and_a_failed_change_keeps_it(tmp_path):
    _, job, _ = new_job(tmp_path, n=1)
    bot = FakeBot()
    first = {"pages": [{"photo": 1, "blocks": ["처음"], "style": "white", "at": 0.62}], "caption": ""}
    R.main([str(job)], bot=bot, model=lambda *a: first, wait=lambda job: None)
    assert [c[0] for c in bot.calls] == ["sendPhoto", "sendMessage"]
    seen = []
    second = {"pages": [{"photo": 1, "blocks": ["처음"], "style": "white", "at": 0.2}], "caption": ""}
    assert R.main([str(job), "--revise", "글씨 위로"], bot=bot, model=lambda *a: seen.append(a) or second) == 0
    assert seen[0][3] == first and seen[0][4] == "글씨 위로"
    assert R.main([str(job), "--revise", "아무거나"], bot=bot, model=lambda *a: None) == 1
    assert J.read_job(job)["plan"] == second and "못 했어요" in bot.said[-1]


def test_the_model_is_called_with_read_only_tools_and_the_saved_token(tmp_path, monkeypatch):
    _, job, _ = new_job(tmp_path, n=1)
    calls = []

    class Done:
        returncode, stdout = 0, json.dumps({"result": '{"pages":[{"photo":1,"blocks":["와!!"]}]}'})

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        return Done()
    token = tmp_path / "token"
    token.write_text("tok\n")
    monkeypatch.setattr(R, "TOKEN_FILE", token)
    plan = R.ask_model(job, J.Jobs.photos(job), "멘트", None, "", run=fake_run)
    assert plan["pages"][0]["blocks"] == ["와!!"]
    cmd, kw = calls[0]
    assert cmd[cmd.index("--model") + 1] == "sonnet" and cmd[cmd.index("--allowedTools") + 1] == "Read"
    assert kw["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "tok" and kw["cwd"] == str(job)
    assert "킹받는" in cmd[2] and "지어내지 마라" in cmd[2]


def test_edit_texts_sent_one_after_another_are_one_paragraph_per_photo(tmp_path):
    clock = [1_765_000_000.0]
    started = []
    jobs = J.Jobs(tmp_path / ".local", now=lambda: clock[0], start=lambda job, revise="": started.append((job, revise)))
    loose = []
    for i in range(3):
        path = tmp_path / f"{i}.jpg"
        path.write_bytes(jpeg((40 * i, 80, 120)))
        loose.append(path)
    assert jobs.take_text("편집 오늘 동측식당에서 오므라이스 먹음 야르", None, loose) == "started"
    clock[0] += 1
    assert jobs.take_text("편집 오늘 점심 라멘", None, []) == "added"
    clock[0] += 30
    assert jobs.take_text("편집 노브랜드버거 혜자", None, []) == "added"
    job = started[0][0]
    data = J.read_job(job)
    assert len(started) == 1 and data["text"] == "오늘 동측식당에서 오므라이스 먹음 야르\n\n오늘 점심 라멘\n\n노브랜드버거 혜자"
    assert R.plain(data["text"], 3)["pages"][2]["blocks"] == ["노브랜드버거 혜자"]
    data["state"] = "drawing"
    J.write_job(job, data)
    assert jobs.take_text("편집 2번 글씨 위로", None, []) == "changed" and started[-1] == (job, "2번 글씨 위로")
    data["state"] = "collecting"
    J.write_job(job, data)
    clock[0] += 200                                         # too late to be a paragraph: a change
    assert jobs.take_text("편집 전부 검은 상자", None, []) == "changed"
