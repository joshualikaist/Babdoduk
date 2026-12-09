# -*- coding: utf-8 -*-
"""The owner's photo posts from Telegram (scripts/postedit/, docs/POST_EDIT.md): synthetic photos and a fake
bot and model only."""
from __future__ import annotations

import io
import json

import pytest
from PIL import Image

from postedit import jobs as J
from postedit import run as R
from postedit.render import H, W, render

T0 = 1_765_000_000.0


def jpeg(color=(90, 120, 150), size=(800, 1000)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


class FakeBot:
    chat_id = "42"

    def __init__(self, fail=()):
        self.calls, self.said, self.next, self.fail = [], [], 500, list(fail)

    def _call(self, method, payload, files=None):
        if method in self.fail:
            self.fail.remove(method)
            raise RuntimeError("TELEGRAM_TRANSPORT_FAILED")
        self.calls.append((method, payload, sorted(files or {})))
        if method == "sendMediaGroup":
            out = [{"message_id": self.next + i} for i in range(len(payload["media"]))]
            self.next += len(out)
            return out
        self.next += 1
        return {"message_id": self.next - 1}

    def say(self, text):
        self.said.append(text)


@pytest.fixture
def world(tmp_path):
    clock = {"t": T0}
    started = []
    jobs = J.Jobs(tmp_path / ".local", now=lambda: clock["t"], start=lambda job, revise="": started.append((job, revise)))
    made = []

    def photos(n):
        out = []
        for i in range(n):
            path = tmp_path / f"loose-{len(made)}.jpg"
            path.write_bytes(jpeg((40 * i, 80, 120)))
            made.append(path)
            out.append(path)
        return out
    return jobs, clock, started, photos


def finish(job, **extra):
    data = J.read_job(job)
    data.update(extra)
    J.write_job(job, data)


# --- drawing --------------------------------------------------------------------------------------------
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


def test_the_crop_keeps_the_subject_the_model_points_at(tmp_path):
    img = Image.new("RGB", (2000, 1000), (20, 20, 20))
    img.paste((230, 30, 30), (1800, 400, 1950, 600))       # the subject, far right
    photo = tmp_path / "wide.jpg"
    img.save(photo)
    centred = Image.open(render(photo, [], "white", 0.6, tmp_path / "a.jpg"))
    focused = Image.open(render(photo, [], "white", 0.6, tmp_path / "b.jpg", focus=(0.94, 0.5)))
    red = lambda im: sum(1 for x in range(0, W, 20) if im.getpixel((x, H // 2))[0] > 150)  # noqa: E731
    assert red(centred) == 0 and red(focused) > 0


def test_emoji_and_a_long_word_do_not_break_the_drawing(tmp_path):
    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg())
    render(photo, ["🔥🔥 대박 ❤️", "가" * 60], "black", 0.62, tmp_path / "o.jpg")
    from postedit.render import clean
    assert clean("🔥 대박 ❤️!") == "대박 !"


# --- which messages make which post -----------------------------------------------------------------------
def test_photos_then_edit_texts_one_per_photo_while_the_post_gathers(world):
    jobs, clock, started, photos = world
    assert jobs.take_text("편집해줘 오늘 동측식당에서 오므라이스 먹음 야르", None, photos(3)) == "started"
    clock["t"] += 20
    assert jobs.take_text("편집 오늘 점심 라멘", None, []) == "added"
    assert jobs.take_text("편집: 노브랜드버거 진짜 혜자\n줄 엄청 김", None, []) == "added"
    (job, revise), = started
    data = J.read_job(job)
    assert revise == "" and data["from_text"] and len(J.Jobs.photos(job)) == 3
    assert data["texts"] == ["오늘 동측식당에서 오므라이스 먹음 야르", "오늘 점심 라멘", "노브랜드버거 진짜 혜자\n줄 엄청 김"]
    assert R.skeleton(data, 3) == [{"photo": 1, "boxes": ["오늘 동측식당에서 오므라이스 먹음 야르"]},
                                   {"photo": 2, "boxes": ["오늘 점심 라멘"]},
                                   {"photo": 3, "boxes": ["노브랜드버거 진짜 혜자", "줄 엄청 김"]}]


def test_one_photo_takes_every_line_and_every_text_as_its_boxes(world):
    jobs, clock, started, photos = world
    jobs.take_text("편집 학교 가는데 버스 또 잘못탐\n화낼 힘도 없다", None, photos(1))
    jobs.take_text("편집 다시는 실수 안 함", None, [])
    data = J.read_job(started[0][0])
    assert R.skeleton(data, 1) == [{"photo": 1, "boxes": ["학교 가는데 버스 또 잘못탐", "화낼 힘도 없다", "다시는 실수 안 함"]}]
    assert R.lines("가\n나\n다\n라\n마") == ["가", "나", "다", "라\n마"]       # at most four boxes
    assert R.skeleton({"texts": ["하나"]}, 3) is None                       # three photos, one line: the model spreads


def test_a_second_batch_of_photos_is_a_second_post(world):
    jobs, clock, started, photos = world
    jobs.take_text("편집 첫 게시물", None, photos(2))
    clock["t"] += 5
    assert jobs.take_text("편집 둘째 게시물", None, photos(1)) == "started"   # new photos: not a paragraph
    assert len(started) == 2 and len(J.Jobs.photos(started[1][0])) == 1


def test_an_edit_text_without_new_photos_is_late_while_drawing_and_explained_after(world):
    jobs, clock, started, photos = world
    jobs.take_text("편집 하나", None, photos(2))
    job = started[0][0]
    finish(job, state="drawing")
    assert jobs.take_text("편집 둘", None, []) == "late"
    assert started[-1][0] == job and "둘" in started[-1][1] and "다음 사진" in started[-1][1]
    finish(job, state="done")
    assert jobs.take_text("편집 셋", None, []) == "nophotos"
    assert jobs.take_text("편집", None, []) == "nophotos"


def test_changes_come_by_reply_or_by_su_jeong(world):
    jobs, clock, started, photos = world
    assert jobs.take_text("수정 글씨 위로", None, []) == ""            # nothing to change yet
    jobs.take_text("편집 하나", None, photos(1))
    job = started[0][0]
    finish(job, state="done", replies=[500, 501])
    assert jobs.take_text("2번 글씨 위로", 501, []) == "changed" and started[-1] == (job, "2번 글씨 위로")
    assert jobs.take_text("편집 전부 검은 상자로", 500, []) == "changed" and started[-1] == (job, "전부 검은 상자로")
    assert jobs.take_text("수정해줘: 멘트 더 웃기게", None, []) == "changed" and started[-1] == (job, "멘트 더 웃기게")
    assert jobs.take_text("수정", None, []) == "" and jobs.take_text("레이더 멈춘 것 같아", None, []) == ""
    assert jobs.take_text("2번 글씨 위로", 777, []) == ""              # a reply to something else


def test_an_album_captioned_edit_opens_a_post_and_its_album_joins(world):
    jobs, clock, started, photos = world
    assert jobs.take_photo(jpeg(), "편집 오늘 버스", "g1", 10) == "started"
    assert jobs.take_photo(jpeg(), "", "g1", 11) == "added"
    assert not jobs.wants("", "other") and jobs.take_photo(jpeg(), "", "other", 12) == ""
    job = started[0][0]
    assert [p.name for p in J.Jobs.photos(job)] == ["000000000010.jpg", "000000000011.jpg"]
    assert oct((job / "000000000010.jpg").stat().st_mode)[-3:] == "600" and not J.read_job(job)["from_text"]


def test_only_the_newest_posts_are_kept(world):
    jobs, clock, started, photos = world
    for i in range(J.KEEP + 3):
        clock["t"] += 1
        jobs.take_photo(jpeg(), "편집", f"g{i}", i)
    assert len(jobs.jobs()) == J.KEEP


# --- the question for words without "편집" ---------------------------------------------------------------
def test_words_without_edit_after_photos_are_held_until_a_button(world):
    jobs, clock, started, photos = world
    assert jobs.hold("오므라이스 겁나 야르", []) == ""                 # no photos: an ordinary message
    loose = photos(3)
    assert jobs.hold("오므라이스 겁나 야르", loose) == "ask"
    assert jobs.hold("라멘도 먹음", loose) == "held"
    pid = jobs.pending()["id"]
    assert jobs.decide("go", "000000000000", loose) == ("gone", [])
    assert jobs.decide("go", pid, loose) == ("started", [])
    data = J.read_job(started[0][0])
    assert data["texts"] == ["오므라이스 겁나 야르", "라멘도 먹음"] and jobs.pending() is None
    assert jobs.decide("go", pid, loose) == ("gone", [])


def test_just_a_message_goes_to_the_ops_agent_and_its_photos_are_not_a_post(world):
    jobs, clock, started, photos = world
    loose = photos(1)
    jobs.hold("이 화면 뭐야?", loose)
    clock["t"] += 30
    assert jobs.decide("no", jobs.pending()["id"], loose) == ("message", ["이 화면 뭐야?"])
    assert jobs.cutoff() == clock["t"] and started == []


def test_photos_left_without_words_are_asked_about_once(world):
    jobs, clock, started, photos = world
    assert jobs.nudge([T0 - 30]) == ""                                  # too soon
    pid = jobs.nudge([T0 - 100])
    assert pid and jobs.pending()["texts"] == []
    assert jobs.nudge([T0 - 100]) == ""                                 # already asked
    clock["t"] += J.PENDING_MINUTES * 60
    assert jobs.expire() == [] and jobs.pending() is None               # no words to hand on
    assert jobs.quiet_before() == clock["t"] and jobs.nudge([T0 - 100]) == ""
    assert jobs.cutoff() < T0 - 100                                     # still usable for a later "편집"


def test_an_unanswered_question_hands_its_words_to_the_ops_agent(world):
    jobs, clock, started, photos = world
    jobs.hold("포털 왜 멈춤?", photos(1))
    clock["t"] += J.PENDING_MINUTES * 60 - 1
    assert jobs.expire() == []
    clock["t"] += 1
    assert jobs.expire() == ["포털 왜 멈춤?"] and jobs.pending() is None


def test_an_edit_text_settles_an_open_question(world):
    jobs, clock, started, photos = world
    loose = photos(2)
    jobs.hold("오므라이스", loose)
    assert jobs.take_text("편집 오므라이스 겁나 야르", None, loose) == "started" and jobs.pending() is None


# --- the shape, the model and the fallback -------------------------------------------------------------------
def test_the_shape_is_the_owners_and_the_model_only_rewords_it():
    skel = [{"photo": 1, "boxes": ["버스 잘못탐", "화낼 힘도 없음"]}, {"photo": 2, "boxes": ["라멘"]}]
    plan = R.checked({"pages": [{"photo": 2, "blocks": ["버스 또 잘못 탐!!", "화낼 힘도 없다.."], "at": 0.3, "fx": 2, "fy": "x"},
                                {"photo": 1, "blocks": ["라멘", "덤"], "style": "black"}], "caption": "c"}, 2, skel)
    assert [p["photo"] for p in plan["pages"]] == [1, 2]
    assert plan["pages"][0]["blocks"] == ["버스 또 잘못 탐!!", "화낼 힘도 없다.."] and plan["pages"][0]["fx"] == 1.0
    assert plan["pages"][0]["fy"] is None and plan["pages"][1]["blocks"] == ["라멘\n덤"] and plan["verbatim"] == []
    short = R.checked({"pages": [{"photo": 1, "blocks": ["x"]}, {"photo": 2, "blocks": ["라멘!!"]}]}, 2, skel)
    assert short["pages"][0]["blocks"] == ["버스 잘못탐", "화낼 힘도 없음"] and short["verbatim"] == [1]
    assert R.checked({"pages": [{"photo": 1, "blocks": ["x"]}]}, 2, skel)["verbatim"] == [1, 2]


def test_a_free_plan_is_checked_before_drawing():
    plan = R.checked({"pages": [{"photo": 2, "blocks": ["a", "", "b", "c", "d", "e"], "style": "pink", "at": 3},
                                {"photo": 9, "blocks": ["x"]}, "junk"], "caption": "c"}, 3)
    assert plan["pages"] == [R.page(2, ["a", "b", "c", "d"], "white", 0.85)] and plan["verbatim"] == []
    assert R.checked({"pages": []}, 3) is None
    assert R.first_json('생각 중... {"pages": [{"photo": 1}]} 끝') == {"pages": [{"photo": 1}]}


def test_without_the_model_the_owners_words_go_on_as_written():
    two = R.plain({"texts": ["하나", "둘\n셋"]}, 2)
    assert [p["blocks"] for p in two["pages"]] == [["하나"], ["둘", "셋"]] and two["verbatim"] == [1, 2] and two["caption"] == ""
    spread = R.plain({"texts": ["하나\n\n둘\n\n셋"], "text": "하나\n\n둘\n\n셋"}, 2)
    assert [p["blocks"] for p in spread["pages"]] == [["하나"], ["둘", "셋"]]
    assert [p["blocks"] for p in R.plain({"texts": [""]}, 2)["pages"]] == [[], []]


def test_the_model_is_called_with_read_only_tools_the_saved_token_and_the_fixed_shape(world, monkeypatch, tmp_path):
    jobs, clock, started, photos = world
    jobs.take_text("편집 하나\n둘", None, photos(1))
    job = started[0][0]
    calls = []

    class Done:
        returncode, stdout = 0, json.dumps({"result": '{"pages":[{"photo":1,"blocks":["하나!!","둘?!"],"fx":0.3,"fy":0.7}]}'})

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        return Done()
    token = tmp_path / "token"
    token.write_text("tok\n")
    monkeypatch.setattr(R, "TOKEN_FILE", token)
    skel = R.skeleton(J.read_job(job), 1)
    plan = R.ask_model(job, J.Jobs.photos(job), "하나\n둘", None, "", skel, run=fake_run)
    assert plan["pages"][0]["blocks"] == ["하나!!", "둘?!"] and (plan["pages"][0]["fx"], plan["pages"][0]["fy"]) == (0.3, 0.7)
    cmd, kw = calls[0]
    assert cmd[cmd.index("--model") + 1] == "sonnet" and cmd[cmd.index("--allowedTools") + 1] == "Read"
    assert kw["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "tok" and kw["cwd"] == str(job)
    assert "킹받는" in cmd[2] and "지어내지 마라" in cmd[2] and '1번 사진: ["하나", "둘"]' in cmd[2]


# --- the run ------------------------------------------------------------------------------------------------
def new_post(world, n=3, texts=("버스 잘못탐", "라멘", "버거")):
    jobs, clock, started, photos = world
    jobs.take_text("편집 " + texts[0], None, photos(n))
    for t in texts[1:]:
        jobs.take_text("편집 " + t, None, [])
    return started[-1][0]


def test_a_post_is_drawn_and_sent_with_its_text_apart_and_its_messages_remembered(world):
    job = new_post(world)
    bot = FakeBot()
    seen = []

    def model(job, photos, text, previous, ask, skel):
        seen.append((previous, ask, skel))
        return {"pages": [R.page(s["photo"], [b + "!!" for b in s["boxes"]], at=0.4) for s in skel],
                "caption": "오늘의 일기 #카이스트", "verbatim": []}
    assert R.main([str(job)], bot=bot, model=model, wait=lambda job: None) == 0
    assert seen[0][0] is None and seen[0][1] == "" and len(seen[0][2]) == 3
    assert sorted(p.name for p in (job / "out").iterdir()) == ["01.jpg", "02.jpg", "03.jpg"]
    assert [c[0] for c in bot.calls] == ["sendMediaGroup", "sendMessage", "sendMessage"]
    assert bot.calls[1][1]["text"] == "오늘의 일기 #카이스트" and "바로 위가 게시글 문구" in bot.calls[2][1]["text"]
    data = J.read_job(job)
    assert data["state"] == "done" and data["plan"]["pages"][0]["blocks"] == ["버스 잘못탐!!"]
    assert data["replies"] == [500, 501, 502, 503, 504]


def test_without_the_model_the_post_still_comes_and_says_so(world):
    job = new_post(world, n=2, texts=("하나", "둘"))
    bot = FakeBot()
    assert R.main([str(job)], bot=bot, model=lambda *a: None, wait=lambda job: None) == 0
    assert [p["blocks"] for p in J.read_job(job)["plan"]["pages"]] == [["하나"], ["둘"]]
    assert [c[0] for c in bot.calls] == ["sendMediaGroup", "sendMessage"]
    assert "쓰신 말 그대로" in bot.calls[-1][1]["text"]


def test_a_change_starts_from_the_last_plan_and_a_failed_change_keeps_it(world):
    job = new_post(world, n=1, texts=("처음",))
    bot = FakeBot()
    first = {"pages": [R.page(1, ["처음"])], "caption": "", "verbatim": []}
    R.main([str(job)], bot=bot, model=lambda *a: first, wait=lambda job: None)
    assert [c[0] for c in bot.calls] == ["sendPhoto", "sendMessage"]
    seen = []
    second = {"pages": [R.page(1, ["처음"], at=0.2)], "caption": "", "verbatim": []}
    assert R.main([str(job), "--revise", "글씨 위로"], bot=bot, model=lambda *a: seen.append(a) or second) == 0
    assert seen[0][3] == first and seen[0][4] == "글씨 위로" and seen[0][5] is None
    assert R.main([str(job), "--revise", "아무거나"], bot=bot, model=lambda *a: None) == 1
    assert J.read_job(job)["plan"] == second and "못 했어요" in bot.said[-1]


def test_a_broken_photo_is_left_out_and_a_telegram_hiccup_is_retried(world):
    job = new_post(world, n=2, texts=("하나", "둘"))
    J.Jobs.photos(job)[1].write_bytes(b"\xff\xd8\xffnot really a jpeg")
    bot = FakeBot(fail=["sendPhoto"])
    assert R.main([str(job)], bot=bot, model=lambda *a: None, wait=lambda job: None, sleep=lambda s: None) == 0
    assert [c[0] for c in bot.calls] == ["sendPhoto", "sendMessage"]
    assert "2번 사진은 열 수 없어서 뺐어요" in bot.calls[-1][1]["text"]


def test_anything_that_breaks_is_told_to_the_owner(world):
    job = new_post(world, n=1, texts=("하나",))
    bot = FakeBot()

    def model(*a):
        raise KeyError("boom")
    assert R.main([str(job)], bot=bot, model=model, wait=lambda job: None) == 1
    assert J.read_job(job)["state"] == "failed" and "문제가 생겼어요" in bot.said[-1]


def test_the_wait_ends_early_once_every_photo_has_its_words(world):
    tick = {"t": 0.0}
    sleep, now = (lambda s: tick.__setitem__("t", tick["t"] + s)), (lambda: tick["t"])
    R.wait_quiet(new_post(world, n=3), sleep=sleep, now=now)
    assert R.QUIET_SECONDS <= tick["t"] < R.TEXT_QUIET_SECONDS
    tick["t"] = 0.0
    R.wait_quiet(new_post(world, n=1, texts=("하나",)), sleep=sleep, now=now)
    assert tick["t"] >= R.TEXT_QUIET_SECONDS                          # one photo: time for more boxes
