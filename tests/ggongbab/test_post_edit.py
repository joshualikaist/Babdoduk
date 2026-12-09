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
    render(photo, ["🔥🔥 대박 ❤️", "가" * 60, "*강조* 반쯤*"], "black", 0.62, tmp_path / "o.jpg")
    from postedit.render import clean, pieces, runs
    assert clean("🔥 대박\ufe0e ❤️!") == "🔥 대박 ❤️!"                     # emoji are drawn now, in colour
    assert pieces("라멘 🔥 *고트*") == [("라멘 ", False, False), ("🔥", False, True), (" ", False, False), ("고트", True, False)]
    assert runs("별 하나* 뿐") == [("별 하나* 뿐", False)]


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
    plan = R.checked({"pages": [{"photo": 2, "blocks": ["a", "", "b", "c", "d", "e"], "style": "purple", "at": 3},
                                {"photo": 3, "blocks": ["x"], "style": {"box": "pink", "font": "잘난체", "size": "huge"}},
                                {"photo": 9, "blocks": ["x"]}, "junk"], "caption": "c",
                      "style": {"filter": "film", "effects": ["neon", "sparkle"]}, "cover": "표지"}, 3)
    assert plan["pages"][0] == R.page(2, ["a", "b", "c", "d"], None, 0.85) and plan["verbatim"] == []
    assert plan["pages"][1]["style"] == {"box": "pink", "font": "jalnan"}
    assert plan["style"] == {"filter": "film", "effects": ["neon"]} and plan["cover"] == "표지"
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
    plan = R.ask_model(job, J.Jobs.photos(job), "하나\n둘", None, "", skel,
                       {"base": {"tone": "감성"}, "orders": {"box": "yellow"}, "order_text": ["노랑 상자"]}, run=fake_run)
    assert plan["pages"][0]["blocks"] == ["하나!!", "둘?!"] and (plan["pages"][0]["fx"], plan["pages"][0]["fy"]) == (0.3, 0.7)
    cmd, kw = calls[0]
    assert cmd[cmd.index("--model") + 1] == "sonnet" and cmd[cmd.index("--allowedTools") + 1] == "Read"
    assert kw["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "tok" and kw["cwd"] == str(job)
    assert "차분한 감성" in cmd[2] and "지어내지 마라" in cmd[2] and '1번 사진: ["하나", "둘"]' in cmd[2]
    assert "꾸미기 주문 (상자에 넣지 마라): 노랑 상자" in cmd[2] and "box=yellow" in cmd[2]
    assert "요즘 유행 정리" in cmd[2] and "쓰지 말 것" in cmd[2] and "jalnan" in cmd[2]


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

    def model(job, photos, text, previous, ask, skel, look):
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
    keys = [b["callback_data"] for row in bot.calls[2][1]["reply_markup"]["inline_keyboard"] for b in row]
    assert f"pv:looks:{job.name}" in keys and f"pv:undo:{job.name}" in keys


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
    data = J.read_job(job)
    assert data["plan"]["pages"] == second["pages"] and "못 했어요" in bot.said[-1]
    assert [h["pages"] for h in data["history"]] == [first["pages"]]          # ↩️ goes back to the first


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


# --- looks: fonts, styles, orders, buttons (owner 2026-12-09: "글씨체 설정", "효과 맘대로", "기능 막 추가") ----------
from postedit import fonts as F  # noqa: E402
from postedit import style as S  # noqa: E402
from postedit import trends as TR  # noqa: E402


def test_a_machine_without_korean_fonts_still_draws(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "FONT_DIR", tmp_path / "none")
    monkeypatch.setattr(F, "SYSTEM", str(tmp_path / "missing.ttc"))
    F.load.cache_clear()
    F.scale.cache_clear()
    try:
        photo = tmp_path / "p.jpg"
        photo.write_bytes(jpeg((30, 30, 30)))
        img = Image.open(render(photo, ["라멘 맛집!!"], {"font": "jalnan", "box": "yellow"}, 0.5, tmp_path / "o.jpg"))
        assert img.getpixel((W // 2, H // 2))[2] < 120 and min(img.getpixel((W // 2, H // 2))[:2]) > 200   # the yellow box
    finally:
        F.load.cache_clear()
        F.scale.cache_clear()


def test_fonts_are_found_by_number_key_or_korean_name():
    assert F.resolve("3") == F.ALL[2].key and F.resolve("jalnan") == "jalnan" and F.resolve("잘난체") == "jalnan"
    assert F.resolve("여기어때 잘난체") == "jalnan" and F.resolve("99") is None and F.resolve("") is None
    assert F.number("noto") == len(F.ALL) and len({f.key for f in F.ALL}) == len(F.ALL)
    assert all(len(f.sha256) == 64 and f.url.startswith("https://cdn.jsdelivr.net/") for f in F.FONTS)


def test_bracketed_orders_are_looks_not_words():
    assert S.orders("라멘 맛집 [노랑 상자, 손글씨]\n줄 김 [네온]") == ("라멘 맛집\n줄 김", ["노랑 상자, 손글씨", "네온"])
    assert S.parse_order("노랑 상자, 손글씨, 네온") == {"font": "kyobo", "box": "yellow", "effects": ["neon"]}
    assert S.parse_order("검은 상자 노란 글씨 그림자") == {"box": "black", "text": "yellow", "effects": ["shadow"]}
    assert S.parse_order("3번 글씨체 아주 크게 흑백 스토리") == {"font": F.ALL[2].key, "size": "xl", "filter": "bw", "ratio": "9:16"}
    assert S.parse_order("네온 빼", {"effects": ["neon", "grain"]}) == {"effects": ["grain"]}
    assert S.parse_order("반투명 흰 상자 날짜 감성") == {"box": "glass", "datestamp": True, "tone": "감성"}
    data = {"texts": ["라멘 [노랑 상자]", "버거"]}
    assert R.units(data) == ["라멘", "버거"] and R.order_list(data) == ["노랑 상자"]


def test_settings_are_saved_privately_toggled_and_reset(tmp_path):
    root = tmp_path / "post-edit"
    assert S.load_settings(root) == {}
    S.save_setting(root, "font", "jalnan")
    S.save_setting(root, "effects", "neon")
    S.save_setting(root, "watermark", "@babdoduk")
    assert S.save_setting(root, "effects", "grain")["effects"] == ["neon", "grain"]
    assert S.save_setting(root, "effects", "neon")["effects"] == ["grain"]
    assert oct(S.settings_path(root).stat().st_mode)[-3:] == "600"
    assert S.merge(S.load_settings(root))["font"] == "jalnan" and "잘난체" in S.describe(S.load_settings(root))
    assert S.reset_settings(root) == {"watermark": "@babdoduk"}
    assert S.setting_value("ratio", "916") == "9:16" and S.setting_value("box", "plaid") is None
    assert S.setting_value("text", "auto") == "" and S.setting_value("datestamp", "on") is True


def test_every_button_fits_telegram():
    name = "20261209-173612-a1b2c3"
    boards = [S.style_keyboard({}, name), S.text_keyboard({}), S.tone_keyboard({}, name),
              S.font_keyboard("pretendard"), S.font_keyboard("pretendard", "pv:font:", name), R.buttons(name, {})]
    for board in boards:
        datas = [b["callback_data"] for row in board["inline_keyboard"] for b in row]
        assert datas and all(len(d.encode()) <= 64 for d in datas) and all(len(row) <= 8 for row in board["inline_keyboard"])
    assert sum(len(r) for r in S.font_keyboard("x")["inline_keyboard"]) == len(F.ALL)


def test_every_look_draws(tmp_path):
    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg((120, 160, 90), (1200, 1200)))
    for i, preset in enumerate(S.PRESETS):
        look = {k: v for k, v in preset.items() if k != "name"} | {"watermark": "@bab", "align": S.ALIGNS[i % 3]}
        out = render(photo, ["*킹받네* 진짜 🔥", "둘째 상자\n둘째 줄"], look, 0.6, tmp_path / f"{i}.jpg")
        assert Image.open(out).size == (W, H)
    for f in S.FILTERS:
        render(photo, ["필터"], {"filter": f, "size": "s"}, 0.5, tmp_path / f"f-{f}.jpg")
    story = Image.open(render(photo, ["스토리"], {"ratio": "9:16", "size": "xl"}, 0.5, tmp_path / "s.jpg"))
    assert story.size == S.RATIOS["9:16"]


def test_the_look_is_saved_then_orders_then_the_model():
    plan = {"base": {"font": "jalnan", "box": "black"}, "orders": {"box": "yellow"}, "style": {"filter": "bw"},
            "pages": [R.page(1, ["a"], {"box": "pink"}), R.page(2, ["b"], "white")]}
    assert R.styled(plan, plan["pages"][0])["box"] == "pink" and R.styled(plan, plan["pages"][1])["box"] == "white"
    assert R.styled(plan, R.page(3, []))["box"] == "yellow" and R.styled(plan, R.page(3, []))["font"] == "jalnan"
    assert R.styled({}, {"style": "black"})["box"] == "black"                      # a plan from before


def made_post(world, n=2):
    job = new_post(world, n=n, texts=("라멘 [노랑 상자]", "버거")[:n])
    bot = FakeBot()

    def model(job, photos, text, previous, ask, skel, look):
        return {"pages": [R.page(s["photo"], [b + "!!" for b in s["boxes"]]) for s in skel], "caption": "캡션",
                "cover": "오늘의 꽁밥", "style": {}, "verbatim": []}
    assert R.main([str(job)], bot=bot, model=model, wait=lambda job: None) == 0
    return job, bot, model


def test_orders_and_saved_settings_reach_the_drawing(world):
    jobs, clock, started, photos = world
    S.save_setting(jobs.root, "font", "kyobo")
    job, bot, _ = made_post(world)
    plan = J.read_job(job)["plan"]
    assert plan["base"]["font"] == "kyobo" and plan["orders"] == {"box": "yellow"}
    assert [p["blocks"] for p in plan["pages"]] == [["라멘!!"], ["버거!!"]]          # the order is not a word
    img = Image.open(job / "out" / "01.jpg")
    assert any(px[0] > 230 and px[1] > 200 and px[2] < 120 for px in (img.getpixel((x, round(H * 0.62))) for x in range(0, W, 8)))


def test_the_buttons_redraw_and_undo(world):
    job, bot, model = made_post(world)
    run = lambda action: R.main([str(job), "--action", action], bot=bot, model=model, sleep=lambda s: None)  # noqa: E731
    assert run("pick:2") == 0
    plan = J.read_job(job)["plan"]
    assert plan["style"]["font"] == S.PRESETS[1]["font"] and "노랑 줄마다" in bot.calls[-1][1]["text"]
    assert run("font:1") == 0 and J.read_job(job)["plan"]["style"]["font"] == F.ALL[0].key
    assert run("cover") == 0 and len(list((job / "out").glob("*.jpg"))) == 3 and J.read_job(job)["plan"]["cover_on"]
    assert len(J.read_job(job)["history"]) == 3
    assert run("undo") == 0 and not J.read_job(job)["plan"].get("cover_on")
    assert J.read_job(job)["plan"]["style"]["font"] == F.ALL[0].key and len(J.read_job(job)["history"]) == 2
    S.save_setting(job.parent, "box", "mint")
    assert run("restyle") == 0
    plan = J.read_job(job)["plan"]
    assert plan["base"]["box"] == "mint" and plan["orders"] == {} and plan["style"] == {}
    assert run("nonsense") == 1 and run("pick:9") == 1


def test_the_side_buttons_send_without_changing_the_post(world):
    job, bot, model = made_post(world)
    before = J.read_job(job)["plan"]
    sent = len(bot.calls)
    assert R.main([str(job), "--action", "looks"], bot=bot, model=model) == 0
    method, payload, files = bot.calls[-1]
    assert method == "sendPhoto" and len([b for row in payload["reply_markup"]["inline_keyboard"] for b in row]) == len(S.PRESETS)
    assert len(list((job / "looks").glob("0*.jpg"))) == len(S.PRESETS)
    assert R.main([str(job), "--action", "fonts"], bot=bot, model=model) == 0
    assert bot.calls[-1][0] == "sendPhoto" and (job / "fonts.jpg").is_file()
    assert R.main([str(job), "--action", "story"], bot=bot, model=model) == 0
    assert Image.open(sorted((job / "story").glob("*.jpg"))[0]).size == S.RATIOS["9:16"]
    assert R.main([str(job), "--action", "file"], bot=bot, model=model) == 0
    group = [c for c in bot.calls if c[0] == "sendMediaGroup"][-1]
    assert {m["type"] for m in group[1]["media"]} == {"document"}
    assert R.main([str(job), "--action", "captions"], bot=bot, model=model, captions=lambda *a: ["하나 #a", "둘 #b"]) == 0
    assert [c[1]["text"] for c in bot.calls[-3:-1]] == ["하나 #a", "둘 #b"]
    assert J.read_job(job)["plan"] == before and len(bot.calls) > sent
    assert R.main([str(job), "--action", "captions"], bot=bot, model=model, captions=lambda *a: []) == 1


def test_a_new_tone_rewrites_the_words_of_the_last_post(world):
    job, bot, _ = made_post(world)
    S.save_setting(job.parent, "tone", "시크")
    asked = []

    def model(job, photos, text, previous, ask, skel, look):
        asked.append((ask, look["base"]["tone"]))
        return {"pages": [R.page(p["photo"], ["라멘."]) for p in previous["pages"]], "caption": "끝.", "cover": "",
                "style": {}, "verbatim": []}
    assert R.main([str(job), "--action", "retone"], bot=bot, model=model) == 0
    assert "시크" in asked[0][0] and asked[0][1] == "시크"
    plan = J.read_job(job)["plan"]
    assert plan["base"]["tone"] == "시크" and plan["orders"] == {"box": "yellow"} and plan["caption"] == "끝."


def test_a_change_keeps_the_look_the_model_did_not_restate(world):
    job, bot, model = made_post(world)
    R.main([str(job), "--action", "pick:4"], bot=bot, model=model)
    look = J.read_job(job)["plan"]["style"]

    def reword(job, photos, text, previous, ask, skel, look_):
        return R.checked({"pages": [{"photo": 1, "blocks": ["새 말"]}, {"photo": 2, "blocks": ["버거"]}]}, 2)
    assert R.main([str(job), "--revise", "1번 멘트 바꿔"], bot=bot, model=reword) == 0
    plan = J.read_job(job)["plan"]
    assert plan["style"] == look and plan["caption"] == "캡션" and plan["orders"] == {"box": "yellow"}


def test_the_trend_guide_and_its_weekly_study(tmp_path):
    root = tmp_path / "post-edit"
    assert "## 지금 쓰기 좋은 말" in TR.guide(root) and TR.valid(TR.BASELINE.read_text(encoding="utf-8"))
    assert TR.due(root, T0)
    good = TR.BASELINE.read_text(encoding="utf-8").replace("기본판", "새판")

    class Done:
        stdout = json.dumps({"result": "조사했어요!\n" + good})
    calls = []
    root.mkdir()
    assert TR.study(root, run=lambda cmd, **kw: calls.append(cmd) or Done()) and "새판" in TR.guide(root)
    assert calls[0][calls[0].index("--allowedTools") + 1] == "WebSearch,WebFetch"
    assert not TR.due(root, (root / TR.FRESH).stat().st_mtime + 3600)

    class Bad:
        stdout = json.dumps({"result": "몰라요"})
    assert TR.study(root, run=lambda cmd, **kw: Bad()) is None and "새판" in TR.guide(root)
    assert TR.summary(good, 3).count("\n") == 2
