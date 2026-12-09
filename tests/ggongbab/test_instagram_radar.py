# -*- coding: utf-8 -*-
"""Instagram radar (docs/INSTAGRAM_RADAR.md). Fakes only: no Graph API, OpenAI, Telegram or Dooray."""
from __future__ import annotations

import io
import json
import urllib.parse
from datetime import datetime, timedelta

import pytest

from ggongbab.instagram import analyze as an
from ggongbab.instagram import meta_graph as mg
from ggongbab.instagram.radar import Config, Radar, load_accounts
from ggongbab.ops_policy import REASONS

TOKEN = "EAASYNTHETICTOKENnotreal1234567890"
SECRET = "synthetic-app-secret"
NOW = datetime(2026, 10, 7, 9, 0, tzinfo=an.KST).timestamp()


def jpeg(color=(200, 30, 30)) -> bytes:
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), color).save(buffer, "JPEG")
    return buffer.getvalue()


def media(mid, caption, ts="2026-10-05T08:30:00+0000", kind="CAROUSEL_ALBUM", images=2, color=None):
    item = {"id": mid, "caption": caption, "media_type": kind, "permalink": f"https://www.instagram.com/p/{mid}/",
            "timestamp": ts}
    if kind == "CAROUSEL_ALBUM":
        item["children"] = {"data": [{"media_type": "IMAGE", "media_url": f"https://scontent.cdninstagram.com/{mid}-{i}.jpg?oe=1"}
                                     for i in range(images)]}
    elif kind == "VIDEO":
        item["thumbnail_url"] = f"https://scontent.cdninstagram.com/{mid}-thumb.jpg"
    else:
        item["media_url"] = f"https://scontent.cdninstagram.com/{mid}.jpg"
    return item


class Graph:
    def __init__(self, posts=None, errors=None, scopes=mg.REQUIRED_SCOPES, expires=0, usage=None):
        self.posts, self.errors, self.calls = posts or {}, errors or {}, []
        self.scopes, self.expires, self.usage = set(scopes), expires, usage or {}
        self.downloads = []

    def token_status(self):
        return {"valid": True, "scopes": set(self.scopes) | {"public_profile"}, "expires_at": self.expires}

    def discover(self, username, *, limit=10, after=""):
        self.calls.append((username, after))
        if username in self.errors:
            raise self.errors[username]
        items = self.posts.get(username, [])
        start = int(after or 0)
        page = items[start:start + limit]
        paging = {"cursors": {"after": str(start + limit)}} if start + limit < len(items) else {}
        return {"username": username, "media": {"data": page, "paging": paging}}, self.usage

    def download(self, url):
        self.downloads.append(url)
        return jpeg((10, 10, 10)) if "same" in url else jpeg((len(url) % 255, 40, 90))


def judgement(food, confidence, **extra):
    base = dict(is_free_food_event=food, confidence=confidence, event_title="중간고사 간식 이벤트" if food else "오픈랩 공지",
                food_items=["고피자 세트"] if food else [], start_at="2026-10-08T17:30+09:00" if food else None,
                end_at=None, location="스포츠 컴플렉스와 잔디구장 사이" if food else "", language="ko",
                eligibility="과비 납부한 전자과 주/복/부전공 학부생" if food else "", quantity_limit="선착순 100명" if food else None,
                requirements="학생증" if food else None, registration=None, evidence=["고피자"], reason="test")
    base.update(extra)
    return an.Judgement(**base)


class Judge:
    """Answers by a tag in the caption: {model: Judgement}."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, model, content):
        text = content[0]["text"]
        tag = next(t for t in self.answers if t in text)
        self.calls.append((model, tag, sum(1 for c in content if c["type"] == "input_image")))
        answer = self.answers[tag].get(model)
        if isinstance(answer, Exception):
            raise answer
        return answer, 9000, 300


class Bot:
    chat_id = "42"

    def __init__(self):
        self.said, self.asked, self.digests, self.pending, self.answered, self.sent = [], [], [], [], [], []

    def say(self, text):
        self.said.append(text)

    def ask(self, text, media_id, image=None):
        self.asked.append((media_id, text, image is not None))
        return 100 + len(self.asked)

    def digest(self, items):
        self.digests.append(items)

    def updates(self, offset, wait=25):
        out, self.pending = self.pending, []
        return out

    def events(self, updates):
        from ggongbab.instagram.telegram_review import Bot as Real
        return Real("x", self.chat_id).events(updates)

    def answer(self, callback, text):
        self.answered.append(text)

    def _call(self, method, payload, files=None):
        self.sent.append((method, payload))
        return {"message_id": 900}

    def download(self, file_id):
        if file_id == "broken":
            raise RuntimeError("TELEGRAM_TRANSPORT_FAILED")
        return jpeg()


class Writer:
    def __init__(self):
        self.tasks = []

    def create_task(self, mail):
        self.tasks.append(mail)
        return f"post-{len(self.tasks)}"


@pytest.fixture
def root(tmp_path):
    (tmp_path / ".local").mkdir()
    return tmp_path


def radar(root, graph, judge=None, *, bot=None, writer=None, dry_run=False, clock=None):
    clock = clock or {"t": NOW}
    config = Config(version="v26.0", ig_user_id="17841440065235713", token=TOKEN, primary="gpt-6-luna", review="gpt-6.1-terra")
    r = Radar(root, config=config, graph=graph, judge=judge or Judge({}), bot=bot, writer=writer,
              now=lambda: clock["t"], sleep=lambda s: None, dry_run=dry_run)
    r.store.sync_accounts([{"username": "shoutoutto.ee", "display_name": "전자과", "interval_minutes": 120},
                           {"username": "in.cs.tagram", "display_name": "전산학부", "interval_minutes": 180}])
    return r, clock


# --- the Graph client ---------------------------------------------------------------------------
class Opener:
    def __init__(self, body=None, status=200, error=None, headers=None):
        self.body, self.status, self.error, self.requests = body or {}, status, error, []
        self.headers = headers or {"X-App-Usage": '{"call_count": 12, "total_cputime": 3, "total_time": 5}'}

    def __call__(self, request, timeout=None, context=None):
        self.requests.append(request)
        if self.status >= 400:
            import urllib.error
            raise urllib.error.HTTPError(request.full_url, self.status, "x", self.headers,
                                         io.BytesIO(json.dumps({"error": self.error or {}}).encode()))
        outer = self

        class Response(io.BytesIO):
            headers = outer.headers

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return Response(json.dumps(self.body).encode())


def test_graph_sends_get_only_with_the_token_in_a_header_and_an_appsecret_proof():
    opener = Opener({"business_discovery": {"username": "shoutoutto.ee", "media": {"data": []}}})
    client = mg.GraphClient(TOKEN, ig_user_id="17841440065235713", app_secret=SECRET, opener=opener)
    found, headers = client.discover("shoutoutto.ee", limit=10, after="QVFI")
    request = opener.requests[0]
    assert request.get_method() == "GET" and request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in request.full_url and "appsecret_proof=" in request.full_url
    fields = urllib.parse.parse_qs(urllib.parse.urlsplit(request.full_url).query)["fields"][0]
    assert "business_discovery.username(shoutoutto.ee)" in fields and "media.after(QVFI).limit(10)" in fields
    assert "children{media_type,media_url,thumbnail_url}" in fields
    assert mg.usage_percent(headers) == 12


@pytest.mark.parametrize("status, error, kind", [
    (400, {"code": 4}, "rate_limit"), (400, {"code": 80002}, "rate_limit"), (429, {}, "rate_limit"),
    (400, {"code": 190}, "auth"), (400, {"code": 110}, "unsupported"),
    (400, {"code": 100, "error_subcode": 2207013}, "unsupported"), (500, {"code": 1}, "other"),
])
def test_graph_errors_get_a_fixed_kind_and_never_the_token(status, error, kind):
    client = mg.GraphClient(TOKEN, ig_user_id="17841440065235713", opener=Opener(status=status, error=error))
    with pytest.raises(mg.GraphError) as caught:
        client.discover("shoutoutto.ee")
    assert caught.value.kind == kind and TOKEN not in str(caught.value)


def test_usage_reads_both_headers_and_masks_signed_urls():
    buc = json.dumps({"17841440065235713": [{"type": "instagram", "call_count": 85, "total_time": 10}]})
    assert mg.usage_percent({"X-Business-Use-Case-Usage": buc, "X-App-Usage": '{"call_count": 3}'}) == 85
    assert "***" in mg.mask("https://x/y?oe=ABC&access_token=EAA") and "EAA" not in mg.mask("https://x/y?access_token=EAA")


def test_images_come_only_from_instagram_cdns_and_bad_usernames_are_refused():
    client = mg.GraphClient(TOKEN, ig_user_id="17841440065235713", opener=Opener())
    with pytest.raises(mg.GraphError):
        client.download("https://evil.example/x.jpg")
    with pytest.raises(mg.GraphError):
        client.discover("bad name){x}")


# --- collect ---------------------------------------------------------------------------------------
def test_first_run_backfills_thirty_then_only_new_posts_and_images_are_stored_once(root):
    posts = [media(f"9{n:03d}", f"공지 {n}", images=2) for n in range(40)]
    posts[0]["children"]["data"][1]["media_url"] = "https://scontent.cdninstagram.com/same.jpg"
    posts[1]["children"]["data"][0]["media_url"] = "https://scontent.cdninstagram.com/same.jpg"
    graph = Graph({"shoutoutto.ee": posts})
    r, clock = radar(root, graph)
    assert r.collect() == 30
    assert [c[1] for c in graph.calls if c[0] == "shoutoutto.ee"] == ["", "10", "20"]
    assert r.store.account("shoutoutto.ee")["last_media_id"] == "9000"
    hashes = {row["sha256"] for m in range(30) for row in r.store.images(f"9{m:03d}")}
    assert len(list((root / ".local/ig-media").iterdir())) == len(hashes) < 60
    graph.posts["shoutoutto.ee"] = [media("9999", "새 글")] + posts
    clock["t"] += 3 * 3600
    assert r.collect() == 1
    assert r.store.has_post("9999")


def test_posts_before_collect_since_are_never_collected_and_a_pinned_post_does_not_stop_it(root):
    """Owner decision 2026-10-29: start from that week's Monday, not 30 posts per account."""
    (root / "inputs/instagram").mkdir(parents=True)
    (root / "inputs/instagram/accounts.json").write_text(json.dumps({"collect_since": "2026-10-05", "accounts": []}))
    pinned = media("PIN", "고정 공지", ts="2026-09-01T00:00:00+0000")
    recent = [media(f"R{n}", f"글 {n}", ts=f"2026-10-0{6 - n}T03:00:00+0000") for n in range(2)]
    older = [media(f"O{n}", f"옛 글 {n}", ts=f"2026-10-0{4 - n}T03:00:00+0000") for n in range(3)]
    graph = Graph({"shoutoutto.ee": [pinned] + recent + older + [media(f"X{n}", "x", ts="2026-09-01T00:00:00+0000") for n in range(10)]})
    r, clock = radar(root, graph)
    assert r.collect() == 2 and [c[1] for c in graph.calls if c[0] == "shoutoutto.ee"] == [""]
    assert r.store.has_post("R0") and r.store.has_post("R1") and not r.store.has_post("PIN") and not r.store.has_post("O0")
    assert r.store.account("shoutoutto.ee")["last_media_id"] == "R0"
    graph.posts["shoutoutto.ee"] = [pinned, media("NEW", "새 글", ts="2026-10-07T00:00:00+0000")] + recent + older
    clock["t"] += 3 * 3600
    assert r.collect() == 1 and r.store.has_post("NEW")


def test_a_video_keeps_its_thumbnail_and_an_image_its_media_url(root):
    graph = Graph({"shoutoutto.ee": [media("1", "v", kind="VIDEO"), media("2", "i", kind="IMAGE")]})
    r, _ = radar(root, graph)
    r.collect()
    assert any("1-thumb" in u for u in graph.downloads) and any(u.endswith("/2.jpg") for u in graph.downloads)
    assert len(r.store.images("1")) == 1 and len(r.store.images("2")) == 1


def test_accounts_are_due_by_their_interval_and_high_usage_doubles_it(root):
    graph = Graph({"shoutoutto.ee": [media("1", "x")]}, usage={"X-App-Usage": '{"call_count": 85}'})
    bot = Bot()
    r, clock = radar(root, graph, bot=bot)
    r.collect()
    assert r.store.get("slow_factor") == 2 and any("2배" in s for s in bot.said)
    clock["t"] += 3 * 3600
    assert [a["username"] for a in r.due()] == []
    clock["t"] += 3 * 3600
    assert {a["username"] for a in r.due()} == {"shoutoutto.ee", "in.cs.tagram"}


def test_a_rate_limit_stops_the_round_and_backs_off_exponentially(root):
    graph = Graph(errors={"in.cs.tagram": mg.GraphError("rate_limit", 4)})
    r, clock = radar(root, graph)
    r.collect()
    first = r.store.get("backoff_until") - clock["t"]
    assert first == 900 and r.backing_off()
    assert [c[0] for c in graph.calls] == ["in.cs.tagram"]
    clock["t"] += 901
    r.store.update_account("in.cs.tagram", last_checked=None)
    r.collect()
    assert r.store.get("backoff_until") - clock["t"] == 1800


def test_an_unsupported_account_is_marked_and_announced_once(root):
    bot = Bot()
    graph = Graph(errors={"in.cs.tagram": mg.GraphError("unsupported", 110)})
    r, clock = radar(root, graph, bot=bot)
    r.collect()
    clock["t"] += 7 * 86400
    r.collect()
    assert r.store.account("in.cs.tagram")["status"] == "unsupported"
    assert sum("in.cs.tagram" in s for s in bot.said) == 1
    assert sum(c[0] == "in.cs.tagram" for c in graph.calls) == 1


def test_a_missing_scope_stops_the_cycle_with_a_telegram_notice(root):
    bot = Bot()
    r, _ = radar(root, Graph(scopes=mg.REQUIRED_SCOPES - {"instagram_manage_insights"}), bot=bot)
    assert r.cycle() == "IG_TOKEN_INVALID"
    assert any("instagram_manage_insights" in s for s in bot.said)


def test_a_token_that_expires_within_a_week_is_announced(root):
    bot = Bot()
    r, _ = radar(root, Graph(expires=NOW + 3 * 86400), bot=bot)
    assert r.check_token() and any("만료" in s for s in bot.said)


# --- analysis: the golden cases (synthetic copies of the three posts) ----------------------------------
GOLDEN = [
    media("Dd1fg2j4Nf", "[KO] 🍕 전자과 중간고사 간식 이벤트! 10/6 (화) 17:30 고피자 세트 선착순 100명", ts="2026-10-05T08:00:00+0000"),
    media("Dd1kD9Iw", "[EN] 🍕 EE midterm snack event! Oct 6 (Tue) 17:30 GOPIZZA, first 100", ts="2026-10-05T08:05:00+0000"),
    media("DeG1R4Njz4m", "[LAB] 전자과 오픈랩 참여 연구실 안내", ts="2026-10-06T01:00:00+0000", images=1),
]


def golden_judge():
    return Judge({"[KO]": {"gpt-6-luna": judgement(True, 0.93)},
                  "[EN]": {"gpt-6-luna": judgement(True, 0.9, language="en", location="between Sports Complex and the field",
                                                   food_items=["GOPIZZA set"], quantity_limit="first 100")},
                  "[LAB]": {"gpt-6-luna": judgement(False, 0.95)}})


def test_golden_food_post_is_confirmed_its_english_twin_merged_and_the_open_lab_dropped(root):
    judge = golden_judge()
    writer = Writer()
    r, _ = radar(root, Graph({"shoutoutto.ee": list(reversed(GOLDEN))}), judge, writer=writer)
    r.collect()
    r.analyze()
    ko, en, lab = (r.store.candidate(m["id"]) for m in GOLDEN)
    assert ko["status"] == en["status"] == "auto_confirmed" and en["merge_group"] == ko["merge_group"] == "Dd1fg2j4Nf"
    extraction = json.loads(ko["extraction_json"])
    assert extraction["start_at"] == "2026-10-08T17:30+09:00" and extraction["quantity_limit"] == "선착순 100명"
    assert lab["status"] == "auto_rejected" and lab["decided_by"] == "prefilter"
    assert all(call[0] == "gpt-6-luna" for call in judge.calls) and all(call[2] == 2 for call in judge.calls)
    r.bridge()
    (task,) = writer.tasks
    assert task.subject.startswith("[인스타 @shoutoutto.ee] 중간고사 간식 이벤트")
    assert "https://www.instagram.com/p/Dd1fg2j4Nf/" in task.body and "https://www.instagram.com/p/Dd1kD9Iw/" in task.body
    assert len(task.images) == 2 and task.mail_id == "instagram-Dd1fg2j4Nf"
    r.bridge()
    assert len(writer.tasks) == 1 and r.store.candidate("Dd1kD9Iw")["dooray_post_id"] == "merged:post-1"


@pytest.mark.parametrize("primary, review, status, by", [
    (judgement(True, 0.6), judgement(True, 0.8), "auto_confirmed", "review"),
    (judgement(True, 0.6), judgement(False, 0.9), "auto_rejected", "review"),
    (judgement(True, 0.6), judgement(True, 0.6), "pending_human", ""),
    (judgement(False, 0.5), judgement(True, 0.7), "pending_human", ""),
])
def test_the_review_model_settles_unsure_posts_and_the_owner_the_rest(root, primary, review, status, by):
    judge = Judge({"[KO]": {"gpt-6-luna": primary, "gpt-6.1-terra": review}})
    r, _ = radar(root, Graph({"shoutoutto.ee": [GOLDEN[0]]}), judge)
    r.collect()
    r.analyze()
    row = r.store.candidate("Dd1fg2j4Nf")
    assert row["status"] == status and row["decided_by"] == by
    assert [c[0] for c in judge.calls] == ["gpt-6-luna", "gpt-6.1-terra"]


def test_a_model_error_leaves_the_post_for_the_next_cycle_and_is_recorded(root):
    judge = Judge({"[KO]": {"gpt-6-luna": RuntimeError("boom")}})
    r, _ = radar(root, Graph({"shoutoutto.ee": [GOLDEN[0]]}), judge)
    r.collect()
    r.analyze()
    assert r.store.candidate("Dd1fg2j4Nf") is None and len(r.store.unanalyzed()) == 1
    run = r.store.db.execute("SELECT error FROM analysis_runs").fetchone()
    assert run["error"] == "RuntimeError"


def test_costs_are_recorded_per_call_and_a_month_over_five_dollars_is_announced(root):
    bot = Bot()
    r, _ = radar(root, Graph({"shoutoutto.ee": [GOLDEN[0]]}), golden_judge(), bot=bot)
    r.collect()
    r.analyze()
    assert r.store.month_cost(0) == pytest.approx(an.cost("gpt-6-luna", 9000, 300))
    r.store.add_run("x", "primary", "gpt-6.1-terra", input_tokens=5_000_000, output_tokens=0, cost=5.0, now=NOW)
    r.cost_check()
    assert any("비용" in s for s in bot.said)


# --- the owner on Telegram ---------------------------------------------------------------------------
def unsure(root, n=1, **kw):
    posts = [media(f"Q{i}", f"[Q{i}] 간식 나눔?", ts=f"2026-10-05T0{i}:00:00+0000") for i in range(n)]
    judge = Judge({f"[Q{i}]": {"gpt-6-luna": judgement(True, 0.5), "gpt-6.1-terra": judgement(True, 0.5)} for i in range(n)})
    bot, writer = Bot(), Writer()
    r, clock = radar(root, Graph({"shoutoutto.ee": posts}), judge, bot=bot, writer=writer, **kw)
    r.collect()
    r.analyze()
    return r, bot, writer, clock


def button(action, media_id, chat=42, update_id=1):
    return {"update_id": update_id, "callback_query": {"id": "cb", "data": f"ig:{action}:{media_id}",
                                                       "from": {"id": chat}, "message": {"chat": {"id": chat}}}}


def test_an_unsure_post_becomes_a_question_and_the_owners_button_decides(root):
    r, bot, writer, _ = unsure(root)
    r.review()
    (asked,) = bot.asked
    assert asked[0] == "Q0" and asked[2] is True and "1차: 꽁밥 0.50 / 2차: 꽁밥 0.50" in asked[1]
    r.bridge()
    assert writer.tasks == []
    bot.pending = [button("ok", "Q0", chat=999, update_id=1)]
    r.review()
    assert r.store.candidate("Q0")["status"] == "pending_human"
    bot.pending = [button("ok", "Q0", update_id=2)]
    r.review()
    assert r.store.candidate("Q0")["status"] == "human_confirmed" and r.store.get("telegram_offset") == 3
    r.bridge()
    assert len(writer.tasks) == 1


def test_a_rejection_is_kept_as_a_label_for_the_next_prompts(root):
    r, bot, writer, _ = unsure(root)
    r.review()
    bot.pending = [button("no", "Q0")]
    r.review()
    r.bridge()
    assert r.store.candidate("Q0")["status"] == "human_rejected" and writer.tasks == []
    assert r.store.recent_labels()[0]["action"] == "reject"
    content = an.user_content("x", "2026-10-05T08:00:00+0000", [], r.store.recent_labels())
    assert "꽁밥 아님" in content[0]["text"]


def test_an_edit_reply_updates_the_fields_and_confirms(root):
    r, bot, writer, _ = unsure(root)
    r.review()
    bot.pending = [button("edit", "Q0")]
    r.review()
    assert bot.sent and bot.sent[-1][1]["reply_markup"] == {"force_reply": True}
    bot.pending = [{"update_id": 5, "message": {"chat": {"id": 42}, "from": {"id": 42}, "text": "시작: 2026-10-08T12:00+09:00\n음식: 샌드위치, 커피",
                                                "reply_to_message": {"message_id": 900}}}]
    r.review()
    row = r.store.candidate("Q0")
    extraction = json.loads(row["extraction_json"])
    assert row["status"] == "human_confirmed" and extraction["start_at"] == "2026-10-08T12:00+09:00"
    assert extraction["food_items"] == ["샌드위치", "커피"]


def test_the_owners_own_messages_and_photos_are_kept_for_claude_with_secrets_masked(root):
    from ggongbab.instagram.telegram_review import read_notes
    r, bot, _, _ = unsure(root)
    r.review()
    bot.pending = [
        {"update_id": 7, "message": {"chat": {"id": 42}, "from": {"id": 42}, "text": "레이더 오류 났어 sk-proj-abcdefghijklmnopqrstuvwxyz"}},
        {"update_id": 8, "message": {"chat": {"id": 42}, "from": {"id": 42}, "photo": [{"file_id": "small"}, {"file_id": "big"}],
                                     "caption": "이 경고 화면"}},
        {"update_id": 9, "message": {"chat": {"id": 999}, "from": {"id": 999}, "text": "someone else"}},
        {"update_id": 10, "message": {"chat": {"id": 42}, "from": {"id": 42}, "photo": [{"file_id": "broken"}]}},
    ]
    r.review()
    notes = read_notes(root / ".local")
    assert [n["text"] for n in notes] == ["레이더 오류 났어 [가림]", "이 경고 화면", ""]
    photo = root / ".local" / notes[1]["photo"].split("/.local/", 1)[1]
    assert photo.read_bytes()[:2] == b"\xff\xd8" and oct(photo.stat().st_mode)[-3:] == "600"
    assert "photo" not in notes[2]
    assert oct((root / ".local/telegram-inbox.jsonl").stat().st_mode)[-3:] == "600"
    assert sum("메모로 저장했습니다" in t for t in bot.said) == 2     # a photo alone waits quietly
    assert r.store.candidate("Q0")["status"] == "pending_human"


def test_an_edit_reply_is_not_kept_as_a_note(root):
    from ggongbab.instagram.telegram_review import read_notes
    r, bot, _, _ = unsure(root)
    r.review()
    bot.pending = [button("edit", "Q0")]
    r.review()
    bot.pending = [{"update_id": 5, "message": {"chat": {"id": 42}, "from": {"id": 42}, "text": "장소: 창의학습관",
                                                "reply_to_message": {"message_id": 900}}}]
    r.review()
    assert read_notes(root / ".local") == []


def test_the_inbox_keeps_only_the_latest_notes_and_photos(root, monkeypatch):
    from ggongbab.instagram import telegram_review as tr
    monkeypatch.setattr(tr, "INBOX_KEEP", 3)
    monkeypatch.setattr(tr, "PHOTO_KEEP", 2)
    for i in range(5):
        tr.keep_note(root / ".local", f"n{i}", NOW + i, photo=jpeg())
    assert [n["text"] for n in tr.read_notes(root / ".local")] == ["n2", "n3", "n4"]
    assert len(list((root / ".local" / tr.INBOX_PHOTOS).iterdir())) == 2


def test_only_the_owners_own_private_chat_is_read_never_a_group_or_another_sender():
    from ggongbab.instagram.telegram_review import Bot as Real
    bot = Real("t", "42")

    def msg(chat, sender, text="로그인"):
        out = {"update_id": 1, "message": {"chat": {"id": chat}, "text": text}}
        if sender is not None:
            out["message"]["from"] = {"id": sender}
        return out

    def tap(chat, sender, data="login:go"):
        out = {"update_id": 1, "callback_query": {"id": "c", "data": data, "message": {"chat": {"id": chat}}}}
        if sender is not None:
            out["callback_query"]["from"] = {"id": sender}
        return out

    assert bot.events([msg(42, 42), tap(42, 42)]) == [("text", "로그인", None), ("login", "c")]
    for chat, sender in ((42, 7), (42, None), (-1001234567890, 42), (-42, 42), (7, 7), (7, 42)):
        assert bot.events([msg(chat, sender), tap(chat, sender), tap(chat, sender, "agent:ok:0123456789ab")]) == [], (chat, sender)
    group = Real("t", "-1001234567890")
    assert group.events([msg(-1001234567890, -1001234567890), tap(-1001234567890, 42)]) == []


def test_the_chat_finder_lists_only_private_chats_whose_sender_is_the_chat(tmp_path, monkeypatch):
    import alert_push

    def opener(url, timeout=None):
        updates = [{"message": {"chat": {"id": 4242, "type": "private", "first_name": "A"}, "from": {"id": 4242}}},
                   {"message": {"chat": {"id": -1009, "type": "group"}, "from": {"id": 4242}}},
                   {"message": {"chat": {"id": 7777, "type": "private", "first_name": "B"}, "from": {"id": 7778}}},
                   {"message": {"chat": {"id": 8888, "type": "private", "first_name": "C"}}}]
        return io.BytesIO(json.dumps({"ok": True, "result": updates}).encode())

    assert alert_push.telegram_chats("t", opener=opener) == [("4242", "A")]
    monkeypatch.setattr(alert_push, "CONFIG", tmp_path / "alert-push.json")
    assert alert_push.main(["--use-telegram", "--chat-id", "-1001234567890"]) == 1
    assert not (tmp_path / "alert-push.json").exists()


def test_images_of_finished_posts_are_deleted_after_fourteen_days_and_shared_files_stay(root):
    posts = [media("KEEP", "[KEEP] 간식 나눔", images=1), media("DROP", "[DROP] 오픈랩", images=1),
             media("SKIP", "동아리 소개", kind="IMAGE")]
    posts[0]["children"]["data"][0]["media_url"] = "https://scontent.cdninstagram.com/same-a.jpg"
    posts[1]["children"]["data"][0]["media_url"] = "https://scontent.cdninstagram.com/same-b.jpg"
    judge = Judge({"[KEEP]": {"gpt-6-luna": judgement(True, 0.95)}, "[DROP]": {"gpt-6-luna": judgement(False, 0.95)}})
    r, clock = radar(root, Graph({"shoutoutto.ee": posts}), judge, writer=Writer())
    r.collect()
    r.analyze()
    assert r.store.post("SKIP")["prefilter"] == "skip"
    files = {p.name for p in (root / ".local/ig-media").iterdir()}
    assert len(files) == 2
    assert r.store.purge_images(clock["t"] + 13 * 86400) == 0
    removed = r.store.purge_images(clock["t"] + 15 * 86400)
    assert removed == 1
    assert r.store.images("DROP") == [] and r.store.images("SKIP") == [] and len(r.store.images("KEEP")) == 1
    assert {p.name for p in (root / ".local/ig-media").iterdir()} <= files and r.load_images("KEEP")
    assert r.store.post("DROP")["permalink"] and r.store.candidate("DROP")["status"] == "auto_rejected"


def test_more_than_five_questions_a_day_wait_for_a_digest(root):
    r, bot, _, clock = unsure(root, n=7, clock={"t": datetime(2026, 10, 7, 10, 0, tzinfo=an.KST).timestamp()})
    r.review()
    assert len(bot.asked) == 5 and len(r.store.candidates("queued_digest")) == 2
    clock["t"] = datetime(2026, 10, 7, 18, 5, tzinfo=an.KST).timestamp()
    r.review()
    (digest,) = bot.digests
    assert len(digest) == 2 and not r.store.candidates("queued_digest")
    r.review()
    assert len(bot.digests) == 1


def test_events_that_are_over_are_neither_asked_about_nor_handed_over(root):
    """A first run backfills months of posts (2026-10-29: 31 confirmed, all past events)."""
    posts = [media("OLD", "[OLD] 간식 이벤트", ts="2026-09-01T08:00:00+0000"),
             media("ASK", "[ASK] 간식 나눔?", ts="2026-09-01T09:00:00+0000"),
             media("NEW", "[NEW] 간식 이벤트", ts="2026-10-06T08:00:00+0000")]
    judge = Judge({"[OLD]": {"gpt-6-luna": judgement(True, 0.95, start_at="2026-09-03T17:30+09:00")},
                   "[ASK]": {"gpt-6-luna": judgement(True, 0.5, start_at=None),
                             "gpt-6.1-terra": judgement(True, 0.5, start_at=None)},
                   "[NEW]": {"gpt-6-luna": judgement(True, 0.95)}})
    bot, writer = Bot(), Writer()
    r, clock = radar(root, Graph({"shoutoutto.ee": posts}), judge, bot=bot, writer=writer)
    r.collect()
    r.analyze()
    assert [r.store.candidate(m)["status"] for m in ("OLD", "ASK", "NEW")] == ["expired", "expired", "auto_confirmed"]
    r.review()
    r.bridge()
    assert bot.asked == [] and [t.mail_id for t in writer.tasks] == ["instagram-NEW"]
    r.store.update_candidate("NEW", status="auto_confirmed", dooray_post_id=None)
    clock["t"] = datetime(2026, 10, 8, 21, 0, tzinfo=an.KST).timestamp()
    r.bridge()
    assert r.store.candidate("NEW")["status"] == "expired" and len(writer.tasks) == 1


def test_a_confident_confirmation_without_a_time_goes_to_the_owner(root):
    """2026-10-29: a voucher draw and a past orientation recap, both without a time, were confirmed."""
    posts = [media("UND", "[UND] 공유 이벤트 커피 쿠폰"), media("DAT", "[DAT] 간식 이벤트")]
    judge = Judge({"[UND]": {"gpt-6-luna": judgement(True, 0.95, start_at=None, end_at=None)},
                   "[DAT]": {"gpt-6-luna": judgement(True, 0.95)}})
    bot, writer = Bot(), Writer()
    r, _ = radar(root, Graph({"shoutoutto.ee": posts}), judge, bot=bot, writer=writer)
    r.collect()
    r.analyze()
    assert r.store.candidate("UND")["status"] == "pending_human" and r.store.candidate("DAT")["status"] == "auto_confirmed"
    r.review()
    r.bridge()
    assert [m for m, _, _ in bot.asked] == ["UND"] and [t.mail_id for t in writer.tasks] == ["instagram-DAT"]


def test_the_bridge_rereads_each_candidate_before_handing_it_over(root):
    """A status changed while an earlier task was being written (2026-10-29) is respected."""
    posts = [media("ONE", "[ONE] 간식 이벤트", ts="2026-10-05T08:30:00+0000"),
             media("TWO", "[TWO] 피자 이벤트", ts="2026-10-05T09:30:00+0000", color=(1, 2, 3))]
    judge = Judge({"[ONE]": {"gpt-6-luna": judgement(True, 0.95)},
                   "[TWO]": {"gpt-6-luna": judgement(True, 0.95, start_at="2026-10-09T12:00+09:00",
                                                     location="창의학습관", food_items=["피자"])}})

    class Interrupted(Writer):
        def create_task(self, mail):
            r.store.update_candidate("TWO", status="pending_human")
            return super().create_task(mail)

    writer = Interrupted()
    r, _ = radar(root, Graph({"shoutoutto.ee": posts}), judge, writer=writer)
    r.collect()
    r.analyze()
    assert {r.store.candidate(m)["status"] for m in ("ONE", "TWO")} == {"auto_confirmed"}
    r.bridge()
    assert [t.mail_id for t in writer.tasks] == ["instagram-ONE"] and not r.store.candidate("TWO")["dooray_post_id"]


def test_few_shot_examples_take_each_post_once_with_its_latest_verdict(root):
    """2026-10-29: one reject tapped three times filled three of the four example slots."""
    posts = [media(m, f"[{m}] 간식 이벤트", color=(i, 9, 9)) for i, m in enumerate(("P1", "P2", "P3"))]
    judge = Judge({f"[{m}]": {"gpt-6-luna": judgement(True, 0.5), "gpt-6.1-terra": judgement(True, 0.5)}
                   for m in ("P1", "P2", "P3")})
    r, _ = radar(root, Graph({"shoutoutto.ee": posts}), judge)
    r.collect()
    r.analyze()
    for media_id, action in (("P1", "reject"), ("P2", "confirm"), ("P2", "reject"), ("P3", "reject"),
                             ("P3", "reject"), ("P3", "reject")):
        r.store.add_review(media_id, action, now=NOW)
    labels = r.store.recent_labels()
    assert [(row["media_id"], row["action"]) for row in labels] == [("P3", "reject"), ("P2", "reject"), ("P1", "reject")]


def test_the_prompt_takes_info_session_giveaways_but_not_online_draws_recaps_or_graduate_events():
    """2026-10-31: a 학과설명회 with prizes for attendees is a 꽁밥; a share-to-enter voucher draw is not."""
    assert all(word in an.SYSTEM for word in ("학과설명회", "online-only prize draw", "recap", "graduate students"))
    assert "registration" in an.SYSTEM and "경품" in an.SYSTEM


def test_a_single_poster_about_an_info_session_or_giveaway_reaches_the_model():
    assert an.prefilter("2027 전기 학과설명회 안내", 1)
    assert an.prefilter("참석자 경품 추첨!", 1)
    assert not an.prefilter("동아리 신입 부원 모집", 1)


@pytest.mark.parametrize("extraction, posted, past", [
    ({"start_at": "2026-10-07T07:00+09:00"}, "2026-10-01T00:00:00+0000", False),
    ({"start_at": "2026-10-07T05:00+09:00"}, "2026-10-01T00:00:00+0000", True),
    ({"start_at": "2026-10-06T10:00+09:00", "end_at": "2026-10-09T18:00+09:00"}, "2026-10-01T00:00:00+0000", False),
    ({"start_at": None}, "2026-09-30T00:00:00+0000", False),
    ({"start_at": None}, "2026-09-20T00:00:00+0000", True),
    ({"start_at": "곧"}, "2026-10-06T00:00:00+0000", False),
])
def test_an_event_is_over_after_its_end_or_three_hours_after_its_start(extraction, posted, past):
    assert an.is_past(extraction, posted, datetime.fromtimestamp(NOW, an.KST)) is past


def test_mixed_language_twins_are_merged_by_their_start_time():
    ko = {"start_at": "2026-10-08T18:00+09:00", "language": "mixed", "location": "N1 로비", "food_items": ["싸이버거"],
          "quantity_limit": "사전 신청 선착순 80명"}
    en = ko | {"location": "N1 lobby", "food_items": ["Thigh burger"], "quantity_limit": "First 80 people"}
    assert an.same_event(ko, en)
    assert not an.same_event(ko, en | {"quantity_limit": "First 50 people"})
    assert not an.same_event(ko | {"language": "ko"}, en | {"language": "ko"})


def test_a_dry_run_sends_nothing_and_writes_no_task(root):
    r, bot, writer, _ = unsure(root, dry_run=True)
    r.review()
    r.bridge()
    assert bot.asked == [] and writer.tasks == [] and bot.said == []


# --- hygiene -----------------------------------------------------------------------------------------
def test_no_secret_reaches_the_database_the_state_or_the_log(root):
    from ggongbab.instagram.cli import write_state
    from ggongbab.ops_storage import SafeLog
    r, _ = radar(root, Graph({"shoutoutto.ee": GOLDEN}), golden_judge())
    r.log = SafeLog(root / ".local/ops-ig-radar.log")
    r.cycle()
    write_state(r, "IG_RADAR_CYCLE_OK")
    r.log.close()
    for path in (root / ".local").rglob("*"):
        if path.is_file():
            assert TOKEN.encode() not in path.read_bytes() and SECRET.encode() not in path.read_bytes()


def test_the_accounts_file_lists_valid_unique_accounts_with_sane_intervals():
    from pathlib import Path
    from ggongbab.instagram.meta_graph import USERNAME
    root = Path(__file__).resolve().parents[2]
    rows = load_accounts(root)
    names = [row["username"] for row in rows]
    assert names[:3] == ["shoutoutto.ee", "in.cs.tagram", "kaistua_grit"] and len(set(names)) == len(names)
    assert all(USERNAME.fullmatch(n) and n == n.lower() for n in names)
    assert all(60 <= row["interval_minutes"] <= 360 and row["display_name"] for row in rows)
    assert sum(1440 / row["interval_minutes"] for row in rows) <= 300
    graduate = {"kaist_gsa", "kaist_dhcss", "kaist_stp", "kaistbiz", "kaist_gsis", "kaist_future"}
    assert not graduate & set(names)


def test_every_logged_code_is_declared():
    import re
    from pathlib import Path
    source = "".join(p.read_text(encoding="utf-8") for p in
                     (Path(__file__).resolve().parents[2] / "scripts/ggongbab/instagram").glob("*.py"))
    assert set(re.findall(r'"(IG_[A-Z_]+)"', source)) - {"IG_RADAR_BUSY", "IG_CONFIG_REQUIRED"} <= REASONS


def test_the_prefilter_needs_a_food_word_or_a_poster():
    assert an.prefilter("간식 나눔", 1) and an.prefilter("", 3) and not an.prefilter("오픈랩 안내", 1)


def test_only_get_is_ever_used_in_the_graph_module():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[2] / "scripts/ggongbab/instagram/meta_graph.py").read_text(encoding="utf-8")
    assert 'method="GET"' in source and "POST" not in source and "DELETE" not in source
    assert "manage_comments" not in source


# --- asking the cloud refresh to take in what was handed over (2026-11-03) -----------------------
def test_a_handover_asks_for_a_refresh_and_a_quiet_cycle_only_flushes(root):
    writer, calls = Writer(), []
    r, _ = radar(root, Graph({"shoutoutto.ee": list(reversed(GOLDEN))}), golden_judge(), writer=writer)
    r.dispatch = lambda new: calls.append(new) or ("DISPATCHED" if new else "DISPATCH_NOTHING_NEW")
    logs = []
    r.log = logs.append
    r.collect()
    r.analyze()
    r.bridge()
    assert len(writer.tasks) == 1 and calls == [True] and "DISPATCHED" in logs and r.counts["dispatch"] == "DISPATCHED"
    r.counts = {}
    r.bridge()
    assert calls == [True, False] and logs.count("DISPATCHED") == 1


def test_a_dry_run_never_dispatches_and_a_failing_dispatch_never_stops_the_radar(root):
    calls = []
    r, _ = radar(root, Graph({}), dry_run=True)
    r.dispatch = lambda new: calls.append(new) or "DISPATCHED"
    r.request_refresh(True)
    assert calls == []
    r, _ = radar(root, Graph({}))
    logs = []
    r.log = logs.append

    def broken(new):
        raise OSError("network")
    r.dispatch = broken
    r.request_refresh(True)
    assert logs == ["DISPATCH_FAILED"]


def test_a_tip_handed_over_between_cycles_is_dispatched_at_once(root):
    class Tips:
        handed = 0

        def poll(self):
            self.handed += 1

    class QuietBot(Bot):
        def updates(self, offset, wait):
            return []
    calls = []
    r, _ = radar(root, Graph({}), bot=QuietBot())
    r.tips = Tips()
    r.dispatch = lambda new: calls.append(new) or "DISPATCHED"
    r.review(wait=0)
    assert calls == [True] and r.tips.handed == 0
    r.tips.poll = lambda: None
    r.review(wait=0)
    assert calls == [True, False]


def test_the_radar_dispatcher_obeys_the_operator_switch(root, monkeypatch):
    from ggongbab.dooray_radar import RadarFiles
    from ggongbab.instagram.cli import dispatcher
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "config"))
    send = dispatcher(root)
    assert send(True) == "DISPATCH_OFF" and not (root / ".local" / "dispatch-state.json").exists()
    RadarFiles(root).set_dispatch(True, NOW)
    assert send(True) == "DISPATCH_NOT_CONFIGURED"


# --- the 2026-11-03 audit: nothing waits for an unrelated trigger --------------------------------
def test_a_telegram_failure_still_sends_the_refresh_and_a_handed_tip(root):
    class Tips:
        handed = 1

        def poll(self):
            pass

    class DownBot(Bot):
        def updates(self, offset, wait):
            raise RuntimeError("TELEGRAM_TRANSPORT_FAILED")
    calls, logs = [], []
    r, _ = radar(root, Graph({}), bot=DownBot())
    r.tips, r.log = Tips(), logs.append
    r.dispatch = lambda new: calls.append(new) or "DISPATCHED"
    r.review(wait=0)
    assert calls == [True] and r.tips.handed == 0 and logs == ["IG_TELEGRAM_FAILED", "DISPATCHED"]


def test_the_owner_writes_refresh_and_hears_what_happened(root):
    bot = Bot()
    r, _ = radar(root, Graph({}), bot=bot)
    codes = iter(["DISPATCHED", "DISPATCH_DEBOUNCED", "DISPATCH_NOTHING_NEW"])
    calls = []
    r.dispatch = lambda new: calls.append(new) or next(codes)
    bot.pending = [{"update_id": 1, "message": {"chat": {"id": 42}, "from": {"id": 42}, "text": "갱신"}}]
    r.handle_updates(0)
    bot.pending = [{"update_id": 2, "message": {"chat": {"id": 42}, "from": {"id": 42}, "text": " 새로고침! "}}]
    r.handle_updates(0)
    assert calls == [True, True]
    assert bot.said[0].startswith("🔄") and bot.said[1].startswith("⏳")
    assert not (root / ".local" / "telegram-inbox.jsonl").exists()


def test_held_buttons_reach_the_held_checker_and_a_cycle_asks_about_held_events(root):
    class Held:
        def __init__(self):
            self.decided, self.polls = [], 0

        def decide(self, action, event_id, callback):
            self.decided.append((action, event_id))

        def poll(self):
            self.polls += 1
            return 1
    bot = Bot()
    r, _ = radar(root, Graph({}), bot=bot)
    r.held = Held()
    event_id = "8f65a362-a09c-4577-bc5c-d39338c5b7c1"
    bot.pending = [{"update_id": 3, "callback_query": {"id": "c1", "data": f"held:ok:{event_id}",
                                                       "from": {"id": 42}, "message": {"chat": {"id": 42}}}}]
    r.handle_updates(0)
    assert r.held.decided == [("ok", event_id)]
    r.check_held()
    assert r.held.polls == 1 and r.counts["held_asked"] == 1

    def broken():
        raise RuntimeError("supabase down")
    r.held.poll, logs = broken, []
    r.log = logs.append
    r.check_held()
    assert logs == ["HELD_CHECK_FAILED"]


def test_a_blocked_dispatch_is_told_to_the_owner_once(root):
    bot = Bot()
    r, _ = radar(root, Graph({}), bot=bot)
    r.dispatch = lambda new: "DISPATCH_AUTH_FAILED"
    r.request_refresh(True)
    r.request_refresh(False)
    assert len(bot.said) == 1 and "DISPATCH_AUTH_FAILED" in bot.said[0]
    r.dispatch = lambda new: "DISPATCH_TRANSPORT_FAILED"
    from ggongbab.instagram.radar import TRANSPORT_ALERT_AFTER
    for _ in range(TRANSPORT_ALERT_AFTER + 5):
        r.request_refresh(False)
    assert len(bot.said) == 2 and "네트워크" in bot.said[1]


# --- a closed or rejecting Dooray (2026-11-13 incident) -----------------------------------------
class Gate(Writer):
    """A Dooray project that verifies only while `open`; counts every verification attempt."""

    def __init__(self):
        super().__init__()
        self.open, self.checks, self._verified = False, 0, False

    def verify_project(self):
        from ggongbab.web.exit_codes import ProjectNotFound
        self.checks += 1
        if not self.open:
            raise ProjectNotFound("GET /project/v1/projects/1: HTTP 401")
        self._verified = True
        return {}


def test_a_closed_dooray_holds_the_hand_over_and_sends_it_once_dooray_answers(root):
    from ggongbab.instagram.cli import DeferredWriter
    gate = Gate()
    clock = {"t": NOW}
    writer = DeferredWriter(gate, now=lambda: clock["t"])
    judge = Judge({"[ONE]": {"gpt-6-luna": judgement(True, 0.95)}})
    r, _ = radar(root, Graph({"shoutoutto.ee": [media("ONE", "[ONE] 간식 이벤트")]}), judge, writer=writer, clock=clock)
    r.collect()
    r.analyze()
    r.bridge()
    r.bridge()
    assert gate.tasks == [] and gate.checks == 1 and not r.store.candidate("ONE")["dooray_post_id"]
    gate.open = True
    clock["t"] += DeferredWriter.RETRY_SECONDS + 1
    r.bridge()
    assert [t.mail_id for t in gate.tasks] == ["instagram-ONE"] and r.store.candidate("ONE")["dooray_post_id"] == "post-1"
    r.bridge()
    assert gate.checks == 2 and len(gate.tasks) == 1


def test_the_radar_and_its_bot_start_while_dooray_rejects_the_key(root, monkeypatch):
    """Before: verify_project() at start raised and the service died, taking Telegram with it."""
    import ggongbab.config as config_module
    import ggongbab.held as held_module
    import ggongbab.tips as tips_module
    import ggongbab.web.task_writer as tw
    from ggongbab.instagram import cli
    from ggongbab.instagram import telegram_review as tr
    gate, bot = Gate(), Bot()
    monkeypatch.setattr(cli, "Config", lambda: Config(version="v26.0", ig_user_id="17841440065235713", token=TOKEN))
    monkeypatch.setattr(cli, "_openai", lambda: object())
    monkeypatch.setattr(cli, "load_accounts", lambda root: [])
    monkeypatch.setattr(cli, "dispatcher", lambda root: (lambda new: "DISPATCH_NOTHING_NEW"))
    monkeypatch.setattr(config_module, "load_settings", lambda: object())
    monkeypatch.setattr(tw, "TaskWriter", lambda settings: gate)
    monkeypatch.setattr(tr, "credentials", lambda local: ("x", bot.chat_id))
    monkeypatch.setattr(tr, "Bot", lambda token, chat: bot)
    monkeypatch.setattr(tips_module, "build", lambda *a, **k: None)
    monkeypatch.setattr(tips_module, "report_classifier", lambda *a, **k: None)
    monkeypatch.setattr(held_module, "build", lambda *a, **k: None)
    r = cli.build(root, dry_run=False)
    assert r.bot is bot and isinstance(r.writer, cli.DeferredWriter) and not r.writer.verified
    assert "IG_DOORAY_UNVERIFIED" in (root / ".local" / "ops-ig-radar.log").read_text(encoding="utf-8")
    assert [t for t in bot.said if "두레이에 연결되지 않습니다" in t]


def run(hours_ago, status, error=""):
    started = datetime.fromtimestamp(NOW - hours_ago * 3600, an.KST).isoformat()
    return {"status": status, "started_at": started, "error_message": error}


def test_the_cloud_dooray_outage_is_found_only_after_hours_of_failures():
    from ggongbab.instagram.radar import dooray_outage
    refused = "dooray /project/v1/projects/4424523215847914253/posts: HTTP 401"
    assert dooray_outage([run(1, "failed", refused), run(6, "failed", refused), run(30, "ok")], NOW) == (6, 401)
    assert dooray_outage([run(1, "failed", refused), run(2, "failed", refused), run(5, "ok")], NOW) is None
    assert dooray_outage([run(4, "failed", refused), run(5, "ok")], NOW) is None
    assert dooray_outage([run(0.2, "ok"), run(4, "failed"), run(8, "failed")], NOW) is None
    assert dooray_outage([run(0.5, "running"), run(5, "running"), run(9, "running"), run(20, "ok")], NOW) == (9, 0)
    assert dooray_outage([], NOW) is None


def test_the_owner_hears_of_a_cloud_dooray_outage_once_without_the_project_id(root):
    bot = Bot()
    r, clock = radar(root, Graph({}), bot=bot)
    refused = "dooray /project/v1/projects/4424523215847914253/posts: HTTP 401"
    r.ingest = lambda: [run(1, "failed", refused), run(6, "failed", refused), run(30, "ok")]
    r.check_ingest()
    r.check_ingest()
    assert len(bot.said) == 1 and "6시간 넘게" in bot.said[0] and "401" in bot.said[0]
    assert "4424523215847914253" not in bot.said[0]

    def down():
        raise RuntimeError("supabase down")
    codes = []
    r.log, r.ingest = codes.append, down
    r.check_ingest()
    assert codes == ["IG_INGEST_CHECK_FAILED"]


def test_an_album_captioned_edit_becomes_a_photo_post_job_not_notes(root):
    from ggongbab.instagram.telegram_review import read_notes
    from postedit.jobs import Jobs, read_job
    r, bot, _, _ = unsure(root)
    r.review()
    started = []
    r.post_jobs = Jobs(root / ".local", now=r.now,
                       start=lambda job, revise="", action="": started.append((job, revise) if not action else (job, revise, action)))
    me = {"chat": {"id": 42}, "from": {"id": 42}}
    bot.pending = [   # the caption is on the album's second message here, which still opens the job first
        {"update_id": 20, "message": {**me, "message_id": 71, "media_group_id": "A", "photo": [{"file_id": "p1"}]}},
        {"update_id": 21, "message": {**me, "message_id": 72, "media_group_id": "A", "photo": [{"file_id": "p2"}],
                                      "caption": "편집 오늘 버스 또 잘못 탐"}},
        {"update_id": 22, "message": {**me, "message_id": 73, "media_group_id": "A", "photo": [{"file_id": "p3"}]}},
        {"update_id": 23, "message": {**me, "message_id": 74, "photo": [{"file_id": "p4"}], "caption": "이건 메모"}},
    ]
    r.review()
    assert len(started) == 1
    job = started[0][0]
    assert len(Jobs.photos(job)) == 3 and read_job(job)["text"] == "오늘 버스 또 잘못 탐"
    assert [n["text"] for n in read_notes(root / ".local")] == ["이건 메모"]
    assert sum("편집 시작" in t for t in bot.said) == 1
    data = read_job(job)
    data.update(state="done", replies=[900])
    (job / "job.json").write_text(json.dumps(data, ensure_ascii=False))
    bot.pending = [{"update_id": 24, "message": {**me, "message_id": 75, "text": "2번 글씨 위로",
                                                 "reply_to_message": {"message_id": 900}}}]
    r.review()
    assert started[1] == (job, "2번 글씨 위로") and "고쳐 볼게요" in bot.said[-1]
    assert [n["text"] for n in read_notes(root / ".local")] == ["이건 메모"]


def post_radar(root):
    from postedit.jobs import Jobs
    r, bot, _, clock = unsure(root)
    r.review()
    started = []
    r.post_jobs = Jobs(root / ".local", now=r.now,
                       start=lambda job, revise="", action="": started.append((job, revise) if not action else (job, revise, action)))
    return r, bot, clock, started


ME = {"chat": {"id": 42}, "from": {"id": 42}}


def msg(update_id, text=None, photo=None, reply=None):
    message = {**ME, "message_id": 1000 + update_id}
    if text is not None:
        message["text"] = text
    if photo:
        message["photo"] = [{"file_id": photo}]
    if reply:
        message["reply_to_message"] = {"message_id": reply}
    return {"update_id": update_id, "message": message}


def tap(update_id, data):
    return {"update_id": update_id, "callback_query": {"id": f"cb{update_id}", "data": data, "from": {"id": 42},
                                                       "message": {"chat": {"id": 42}}}}


def test_photos_sent_first_and_then_edit_texts_become_one_post(root):
    from postedit.jobs import Jobs, read_job
    r, bot, clock, started = post_radar(root)
    bot.pending = [msg(30, photo="a"), msg(31, photo="b"), msg(32, photo="c")]
    r.review()
    assert started == [] and not any("받았습니다" in t for t in bot.said)       # photos alone wait quietly
    bot.pending = [msg(33, "편집 오늘 학식 오므라이스!!"), msg(34, "편집 라멘"), msg(35, "편집 버거")]
    r.review()
    (job, _), = started
    assert len(Jobs.photos(job)) == 3 and read_job(job)["texts"] == ["오늘 학식 오므라이스!!", "라멘", "버거"]
    assert "사진 3장으로 편집 시작" in bot.said[-3] and bot.said[-1] == "✂️ 3번째 멘트 받았어요."
    from ggongbab.instagram.telegram_review import read_notes
    assert [n["text"] for n in read_notes(root / ".local")] == ["", "", ""]   # the photos only, no words


def test_words_without_edit_after_photos_ask_with_buttons(root):
    from postedit.jobs import read_job
    from ggongbab.instagram.telegram_review import read_notes
    r, bot, clock, started = post_radar(root)
    bot.pending = [msg(40, photo="a"), msg(41, "오므라이스 겁나 야르")]
    r.review()
    question = [p for m, p in bot.sent if m == "sendMessage" and "reply_markup" in p][-1]
    assert "사진 1장 + 멘트 \"오므라이스 겁나 야르\"" in question["text"]
    go = question["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
    assert go.startswith("pe:go:") and [n["text"] for n in read_notes(root / ".local")] == [""]
    bot.pending = [tap(42, go)]
    r.review()
    assert read_job(started[0][0])["texts"] == ["오므라이스 겁나 야르"] and "만들게요" in bot.answered[-1]
    data = read_job(started[0][0])
    data["state"] = "done"                                   # the runner (not run here) has sent it
    (started[0][0] / "job.json").write_text(json.dumps(data, ensure_ascii=False))
    # a second photo and a question: "그냥 메시지예요" hands it to the ops agent, and the photo is no post
    clock["t"] += 5
    bot.pending = [msg(43, photo="z"), msg(44, "이 화면 뭐야?")]
    r.review()
    no = [p for m, p in bot.sent if m == "sendMessage" and "reply_markup" in p][-1]["reply_markup"]["inline_keyboard"][0][1]
    bot.pending = [tap(45, no["callback_data"])]
    r.review()
    assert read_notes(root / ".local")[-1]["text"] == "이 화면 뭐야?" and "메모로 저장했습니다" in bot.said[-1]
    bot.pending = [msg(46, "편집 이것도")]
    r.review()
    assert len(started) == 1 and "편집할 새 사진이 없어요" in bot.said[-1]


def test_photos_left_alone_are_asked_about_once_and_an_unanswered_question_passes(root):
    from ggongbab.instagram.telegram_review import read_notes
    r, bot, clock, started = post_radar(root)
    bot.pending = [msg(50, photo="a")]
    r.review()
    asked = lambda: [p for m, p in bot.sent if m == "sendMessage" and "reply_markup" in p and "pe:go" in json.dumps(p)]  # noqa: E731
    assert asked() == []
    clock["t"] += 100
    r.review()
    r.review()
    assert len(asked()) == 1 and "멘트 없이 알아서" in asked()[0]["text"]
    bot.pending = [msg(51, "근데 포털 멈춤?")]
    r.review()
    assert "위 질문의 버튼" in bot.said[-1]
    clock["t"] += 11 * 60
    r.review()
    assert read_notes(root / ".local")[-1]["text"] == "근데 포털 멈춤?" and len(asked()) == 1


def test_login_and_refresh_words_are_never_taken_for_a_post(root):
    r, bot, clock, started = post_radar(root)
    logins = []
    r.request_login = lambda callback=None: logins.append(1)
    bot.pending = [msg(60, photo="a"), msg(61, "로그인")]
    r.review()
    assert logins == [1] and started == []
    assert not [p for m, p in bot.sent if m == "sendMessage" and "pe:go" in json.dumps(p)]


def test_slash_commands_answer_from_the_menu(root):
    from ggongbab.instagram import commands as c
    r, bot, _, clock = unsure(root)
    now = r.now()
    today = datetime.fromtimestamp(now, c.KST)
    at = lambda days, hour: (today + timedelta(days=days)).replace(hour=hour, minute=0).isoformat()
    r.feed = lambda: {"generatedAt": at(0, 8), "events": [
        {"title": "오늘 간식", "startAt": at(0, 12), "endAt": at(0, 13), "timeText": "12:00 ~ 13:00",
         "location": {"name": "학생회관"}, "food": {"description": "떡"}, "eligibility": "학부생"},
        {"title": "모레 피자", "startAt": at(2, 18), "timeText": "18:00"},
        {"title": "어제 끝남", "startAt": at(-1, 12), "endAt": at(-1, 13)}]}
    me = {"chat": {"id": 42}, "from": {"id": 42}}
    bot.pending = [{"update_id": 40 + i, "message": {**me, "message_id": 90 + i, "text": t}}
                   for i, t in enumerate(["/today", "/week@babdoduk_bot", "/edit", "/뭐야", "/nope"])]
    r.review()
    today_text, week_text, edit_text = bot.said[-5:-2]
    assert "오늘 꽁밥 1건" in today_text and "오늘 간식" in today_text and "📍 학생회관 · 떡" in today_text
    assert "모레 피자" not in today_text and "어제 끝남" not in today_text
    assert "앞으로 7일 꽁밥 2건" in week_text and "모레 피자" in week_text
    assert "사진 편집 쓰는 법" in edit_text
    assert "/today" in bot.said[-1]                      # an unknown command shows the menu
    from ggongbab.instagram.telegram_review import read_notes
    assert read_notes(root / ".local") == []
    assert [m for m, _ in bot.sent if m == "setMyCommands"] == ["setMyCommands"]


def test_command_parsing_and_the_menu_payload():
    from ggongbab.instagram.commands import command, listing, menu
    assert command("/today") == "today" and command(" /WEEK@bot 아무거나") == "week"
    assert command("/start") == "help" and command("/xyz") == "help" and command("today") == "" and command("편집") == ""
    assert menu("42")["scope"] == {"type": "chat", "chat_id": 42} and len(menu("42")["commands"]) == 12
    assert "읽지 못했어요" in listing(None, 0, 1) and "아직 없어요" in listing({"events": []}, 0, 1)


def test_post_buttons_and_photo_files_are_read_from_the_owner_only():
    from ggongbab.instagram.telegram_review import Bot as Real
    bot = Real("t", "42")
    name = "20261209-173612-a1b2c3"
    got = bot.events([tap(1, f"pv:looks:{name}"), tap(2, f"pv:pick:3:{name}"), tap(3, "ps:box:yellow"),
                      tap(4, "ps:tone:킹받는"), tap(5, "pt:study"), tap(6, "pv:looks:../../etc"), tap(7, "ps:box:a:b"),
                      {"update_id": 8, "message": {**ME, "message_id": 77, "caption": "편집 라멘",
                                                   "document": {"file_id": "f1", "mime_type": "image/jpeg"}}},
                      {"update_id": 9, "message": {**ME, "message_id": 78, "document": {"file_id": "f2", "mime_type": "application/pdf"}}}])
    assert got == [("view", "looks", name, "cb1"), ("view", "pick:3", name, "cb2"), ("style", "box", "yellow", "cb3", 0),
                   ("style", "tone", "킹받는", "cb4", 0), ("study", "cb5"), ("photo", "f1", "편집 라멘", "", 77)]


def test_the_post_settings_commands_and_buttons(root):
    from postedit import style as S
    from postedit.jobs import read_job
    r, bot, clock, started = post_radar(root)
    settings = lambda: S.load_settings(root / ".local" / "post-edit")  # noqa: E731
    bot.pending = [msg(70, "/font 잘난체"), msg(71, "/sign @babdoduk"), msg(72, "/style"), msg(73, "/tone"), msg(74, "/font"),
                   msg(75, "/trend")]
    r.review()
    assert settings() == {"font": "jalnan", "watermark": "@babdoduk"}
    methods = [m for m, _ in bot.sent]
    assert methods.count("sendPhoto") == 1 and (root / ".local" / "post-edit" / "font-sheet.jpg").is_file()
    style_msg = [p for m, p in bot.sent if m == "sendMessage" and "편집 기본 모양" in p.get("text", "")][0]
    assert "잘난체" in style_msg["text"] and "서명: @babdoduk" in style_msg["text"]
    assert any("요즘 유행 말" in p.get("text", "") and "pt:study" in json.dumps(p) for m, p in bot.sent)
    bot.pending = [tap(76, "ps:box:yellow"), tap(77, "ps:effects:neon"), tap(78, "ps:ratio:916"), tap(79, "ps:box:plaid"),
                   tap(80, "ps:tone:감성")]
    r.review()
    assert settings()["box"] == "yellow" and settings()["effects"] == ["neon"] and settings()["ratio"] == "9:16"
    assert settings()["tone"] == "감성" and "모르는 설정" in bot.answered[-2]
    bot.pending = [tap(81, "pt:study")]
    r.review()
    assert "꺼져 있어요" in bot.answered[-1]                # no study outside the real radar
    studies = []
    r.study = lambda root_, now, notify=False: studies.append(notify)
    bot.pending = [tap(82, "pt:study")]
    r.review()
    assert True in studies and "공부 시작" in bot.answered[-1]
    # a post made: the buttons under it start the runner with the action; a gone post says so
    bot.pending = [msg(83, photo="a"), msg(84, "편집 라멘")]
    r.review()
    job = started[-1][0]
    data = read_job(job)
    data["state"] = "done"
    (job / "job.json").write_text(json.dumps(data, ensure_ascii=False))
    panel = tap(87, "ps:filter:bw")
    panel["callback_query"]["message"]["message_id"] = 555        # the /style message, edited in place
    bot.pending = [tap(85, f"pv:pick:2:{job.name}"), tap(86, "pv:undo:20000101-000000-abcdef"), panel]
    r.review()
    assert started[-1] == (job, "", "pick:2") and "이제 없어요" in bot.answered[-2]
    assert f"pv:restyle:{job.name}" in json.dumps([p for m, p in bot.sent if m == "editMessageText"][-1])
    bot.pending = [tap(88, "ps:reset:all")]
    r.review()
    assert settings() == {"watermark": "@babdoduk"}
