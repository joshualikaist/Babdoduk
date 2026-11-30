"""Home free-food calendar: a Sunday-first KST month, today and selection states, event markers,
the next-event default, the day panel and its disclosure, loading failures and the layout.
Synthetic data is served to the test browser only; no generated file is read or changed."""
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOST = "home-calendar.invalid"
NOW = "2026-10-01T09:00:00+09:00"
ACCENT = "rgb(190, 24, 93)"
INK = "rgb(30, 29, 26)"
KAIST_E11 = {"name": "창의학습관(E11) 101호", "building": "창의학습관(E11)", "room": "101호"}


def ev(event_id, start, end=None, **extra):
    event = {"id": event_id, "title": event_id, "startAt": start, "endAt": end,
             "food": {"provided": "true", "type": "meal", "description": "샌드위치"},
             "location": dict(KAIST_E11), "registration": None, "sources": [{"type": "dooray", "name": "Dooray"}]}
    event.update(extra)
    return event


FORUM = ev("forum", "2026-10-07T12:00:00+09:00", "2026-10-07T13:00:00+09:00", title="첫수융합포럼",
           food={"provided": "true", "type": "refreshment", "description": "간단한 다과"},
           registration={"required": "true", "deadline": None, "url": "https://forms.gle/example"})
MEETUP = ev("meetup", "2026-10-07T17:00:00+09:00", title="Temp Seoul Meetup",
            location={"name": "KAIST 창업원", "building": "창업원", "room": ""},
            food={"provided": "true", "type": "meal", "description": "식사"},
            registration={"required": "true", "deadline": None, "url": "https://luma.com/example"})
PAST = ev("seminar", "2026-09-29T12:00:00+09:00", "2026-09-29T13:00:00+09:00", title="지난 세미나")
LIVE = {"generatedAt": "2026-10-01T08:30:00+09:00", "events": [FORUM, MEETUP]}
ARCHIVE = {"generatedAt": "2026-10-01T08:30:00+09:00", "windowDays": 30, "events": [PAST]}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", headless=True)
        yield chrome
        chrome.close()


def open_home(browser, live=LIVE, archive=ARCHIVE, now=NOW, lang="ko", size=(390, 844), tz="Asia/Seoul",
              live_status=200, archive_status=200):
    context = browser.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id=tz,
                                  service_workers="block")
    context.add_init_script(f"localStorage.setItem('babdoduk-lang', '{lang}');")

    def handle(route):
        url = urlparse(route.request.url)
        if url.hostname != HOST:
            return route.abort()
        path = unquote(url.path).lstrip("/")
        if path == "data/ggongbab/latest.json":
            return route.fulfill(json=live) if live_status == 200 else route.fulfill(status=live_status, body="")
        if path == "data/ggongbab/archive/index.json":
            return route.fulfill(json=archive) if archive_status == 200 else route.fulfill(status=archive_status, body="")
        if path.startswith("data/"):
            return route.fulfill(status=404, body="")
        file = (ROOT / path).resolve()
        if file.is_file() and ROOT in file.parents:
            return route.fulfill(path=str(file))
        return route.fulfill(status=404, body="")

    context.route("**/*", handle)
    page = context.new_page()
    page.clock.set_fixed_time(now)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(f"https://{HOST}/index.html", wait_until="networkidle")
    page.wait_for_function("document.getElementById('homeCal').dataset.state !== 'loading'")
    return context, page, errors


def cell(page, iso):
    return page.locator(f'#homeCalGrid td[data-date="{iso}"]')


def dots(page, iso):
    return cell(page, iso).evaluate("td => [...td.querySelectorAll('.hc-dot')].map(d => d.classList.contains('is-past') ? 'past' : 'live')")


def answer(page):
    return page.locator("#homeCalAnswer").inner_text()


def day_title(page):
    return " ".join(page.locator(".hc-day-title").inner_text().split())


def test_month_math_is_sunday_first_and_calendar_correct(browser):
    context, page, errors = open_home(browser)
    math = page.evaluate("""() => {
      const C = window.BabdodukHomeCalendar;
      const span = ym => { const g = C.monthGrid(ym); return [g[0][0], g[g.length - 1][6], g.length]; };
      const feb28 = C.monthGrid('2028-02');
      return {oct: span('2026-10'), nov: span('2026-11'), aug: span('2026-08'), feb26: span('2026-02'),
              feb28: span('2028-02'), feb28Has29: feb28.flat().includes('2028-02-29'),
              after29: feb28.flat()[feb28.flat().indexOf('2028-02-29') + 1],
              columnsOk: ['2026-08', '2026-10', '2026-11', '2028-02'].every(ym =>
                C.monthGrid(ym).every(week => week.every((iso, c) => C.weekdaySun(iso) === c))),
              days: ['2026-02', '2027-02', '2028-02', '2000-02', '2100-02', '2026-12'].map(C.daysInMonth),
              sunday: C.weekdaySun('2026-10-04'), saturday: C.weekdaySun('2026-10-10'),
              clamp: [C.shiftMonth('2026-01-31', 1), C.shiftMonth('2028-01-31', 1), C.shiftMonth('2026-03-31', -1)],
              months: [C.addMonths('2026-01', -1), C.addMonths('2026-12', 1), C.addMonths('2026-10', 14)],
              days7: C.addDays('2026-12-28', 7)};
    }""")
    assert math["oct"] == ["2026-09-27", "2026-10-31", 5]
    assert math["nov"] == ["2026-11-01", "2026-12-05", 5]
    assert math["aug"] == ["2026-07-26", "2026-09-05", 6]
    assert math["feb26"] == ["2026-02-01", "2026-02-28", 4]
    assert math["feb28"] == ["2028-01-30", "2028-03-04", 5]
    assert math["feb28Has29"] and math["after29"] == "2028-03-01"
    assert math["columnsOk"]
    assert math["days"] == [28, 28, 29, 29, 28, 31]
    assert math["sunday"] == 0 and math["saturday"] == 6
    assert math["clamp"] == ["2026-02-28", "2028-02-29", "2026-02-28"]
    assert math["months"] == ["2025-12", "2027-01", "2027-12"] and math["days7"] == "2027-01-04"
    assert not errors
    context.close()


def test_rendered_grid_is_sunday_first_with_muted_overflow(browser):
    context, page, _ = open_home(browser)
    heads = page.locator("#homeCalGrid thead th").all_inner_texts()
    assert heads == ["일", "월", "화", "수", "목", "금", "토"]
    titles = [a.get_attribute("title") for a in page.locator("#homeCalGrid thead abbr").all()]
    assert titles == ["일요일", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일"]
    assert page.locator(".hc-month-title").inner_text() == "10월"
    assert page.locator("#homeCalGrid tbody tr").count() == 5
    first = page.locator("#homeCalGrid tbody td").first
    assert first.get_attribute("data-date") == "2026-09-27" and "is-other" in first.get_attribute("class")
    last = page.locator("#homeCalGrid tbody td").last
    assert last.get_attribute("data-date") == "2026-10-31" and "is-other" not in last.get_attribute("class")
    assert "is-other" in cell(page, "2026-09-30").get_attribute("class")
    assert "is-other" not in cell(page, "2026-10-01").get_attribute("class")
    page.locator("[data-hc-step='1']").click()
    assert page.locator(".hc-month-title").inner_text() == "11월"
    first = page.locator("#homeCalGrid tbody td").first
    assert first.get_attribute("data-date") == "2026-11-01" and "is-other" not in first.get_attribute("class")
    last = page.locator("#homeCalGrid tbody td").last
    assert last.get_attribute("data-date") == "2026-12-05" and "is-other" in last.get_attribute("class")
    rows = page.evaluate("Array.from(document.querySelectorAll('#homeCalGrid tbody tr'), r => r.cells.length)")
    assert rows == [7] * 5
    context.close()


@pytest.mark.parametrize("tz, now, today", [
    ("America/Los_Angeles", "2026-10-01T08:00:00+09:00", "2026-10-01"),
    ("Pacific/Kiritimati", "2026-09-30T23:30:00+09:00", "2026-09-30"),
    ("UTC", "2026-10-01T00:05:00+09:00", "2026-10-01"),
])
def test_today_is_the_kst_date_whatever_the_browser_zone(browser, tz, now, today):
    context, page, _ = open_home(browser, now=now, tz=tz)
    current = page.locator('#homeCalGrid td[aria-current="date"]')
    assert current.count() == 1 and current.get_attribute("data-date") == today
    month, day = int(today[5:7]), int(today[8:10])
    assert page.locator("#homeCalToday").inner_text().startswith(f"{month}월 {day}일 (")
    context.close()


def test_next_event_date_is_the_default_when_today_is_empty(browser):
    context, page, _ = open_home(browser)
    assert answer(page) == "오늘은 없어요 · 다음 10월 7일 (수)"
    assert page.locator("#homeCal").get_attribute("data-state") == "empty"
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"
    today = cell(page, "2026-10-01")
    assert today.get_attribute("aria-selected") == "false" and today.get_attribute("aria-current") == "date"
    assert page.locator('#homeCalGrid td[aria-selected="true"]').count() == 1
    assert day_title(page) == "10월 7일 (수)"
    assert page.locator(".hc-ev-title").all_inner_texts() == ["첫수융합포럼", "Temp Seoul Meetup"]
    assert page.locator("#homeCalNext").is_hidden()
    assert "10월 7일" not in page.locator(".hc-ev-btn").first.inner_text()
    today.click()
    assert today.get_attribute("aria-selected") == "true" and page.locator(".hc-empty").inner_text() == "일정 없음"
    assert page.locator(".hc-next-row").count() == 2
    context.close()


def test_today_with_events_is_selected_and_counted(browser):
    live = {"generatedAt": LIVE["generatedAt"], "events": [
        ev("lunch", "2026-10-01T12:00:00+09:00", "2026-10-01T13:00:00+09:00", title="점심 간담회"),
        ev("tea", "2026-10-01T15:00:00+09:00", "2026-10-01T16:00:00+09:00", title="티타임"),
        ev("review", "2026-10-01T10:00:00+09:00", needs_review=True, title="검토 중"),
        ev("unknown", "2026-10-01T11:00:00+09:00", food={"provided": "unknown"}, title="음식 미확인"),
        FORUM]}
    context, page, _ = open_home(browser, live=live)
    assert answer(page) == "오늘 2개 · 12:00부터"
    assert page.locator("#homeCal").get_attribute("data-state") == "ready"
    today = cell(page, "2026-10-01")
    assert today.get_attribute("aria-selected") == "true" and today.get_attribute("aria-current") == "date"
    style = today.locator(".hc-num").evaluate("el => { const s = getComputedStyle(el); return [s.backgroundColor, s.color]; }")
    assert style[0] == ACCENT
    assert day_title(page) == "10월 1일 (목) 오늘"
    assert page.locator(".hc-ev-title").all_inner_texts() == ["점심 간담회", "티타임"]
    assert page.locator(".hc-next-row .hc-next-title").all_inner_texts() == ["첫수융합포럼"]
    assert page.locator(".hc-next-row .hc-next-dish").all_inner_texts() == ["다과"]
    cell(page, "2026-10-07").click()
    selected = cell(page, "2026-10-07").locator(".hc-num").evaluate("el => getComputedStyle(el).backgroundColor")
    ring = today.locator(".hc-num").evaluate("el => [getComputedStyle(el).backgroundColor, getComputedStyle(el).borderTopColor]")
    assert selected == INK
    assert ring == ["rgba(0, 0, 0, 0)", ACCENT]
    context.close()


def test_next_food_row_follows_the_answer_on_phones_when_today_is_empty(browser):
    # Panel review 2026-11-28: with nothing today the answer was only a date; the event itself sat below the month grid.
    context, page, errors = open_home(browser, size=(360, 800))
    soon = page.locator("#homeCalSoon")
    assert soon.is_visible()
    text = soon.inner_text()
    assert "12:00" in text and "첫수융합포럼" in text
    assert page.locator("#homeCalAnswer").bounding_box()["y"] < soon.bounding_box()["y"] < page.locator("#homeCalGrid").bounding_box()["y"]
    assert soon.bounding_box()["height"] <= 24  # one line in the flow ...
    assert soon.locator("button").bounding_box()["height"] >= 44  # ... and a full touch target
    grid = page.locator("#homeCalGrid .hc-grid").bounding_box()
    assert grid["y"] + grid["height"] <= 800  # the calendar still ends inside the first phone screen
    soon.locator("button").click()
    assert page.locator(".hc-ev.is-open .hc-ev-title").inner_text() == "첫수융합포럼"
    assert page.evaluate("document.documentElement.scrollWidth") <= 360 and not errors
    context.close()
    context, page, _ = open_home(browser, size=(1440, 900))
    assert page.locator("#homeCalSoon").is_hidden()  # wide screens already show the day beside the month
    context.close()


def test_next_food_row_steps_aside_when_it_would_push_the_calendar_off_the_first_screen(browser):
    # check_site_ui.py asserts the month grid ends inside a 360x800 screen; the row is extra and must not break that.
    context, page, _ = open_home(browser, size=(360, 800))
    page.evaluate("document.querySelector('#homeCalSoon').hidden = false")
    bottom_with_row = page.evaluate("(() => { const r = document.querySelector('#homeCalGrid .hc-grid').getBoundingClientRect(); return r.bottom + scrollY; })()")
    context.close()
    tight = int(bottom_with_row) - 6  # a screen where the grid only fits without the row (the row is about 22 px)
    context, page, _ = open_home(browser, size=(360, tight))
    assert page.locator("#homeCalSoon").is_hidden()
    grid = page.locator("#homeCalGrid .hc-grid").bounding_box()
    assert grid["y"] + grid["height"] <= tight
    page.set_viewport_size({"width": 360, "height": tight + 120})
    page.wait_for_function("document.querySelector('#homeCalSoon').offsetHeight > 0")
    assert page.locator("#homeCalSoon").is_visible()
    context.close()


def test_todays_first_free_food_is_the_row_when_today_has_food_and_nothing_shows_without_events(browser):
    # Panel review 2026-11-30: on phones today's list began at the bottom edge of the first screen, below the month.
    today = ev("lunch", "2026-10-01T12:00:00+09:00", "2026-10-01T13:00:00+09:00", title="오늘 점심 행사")
    context, page, errors = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": [today, FORUM]})
    soon = page.locator("#homeCalSoon")
    assert soon.is_visible() and "12:00" in soon.inner_text() and "오늘 점심 행사" in soon.inner_text()
    assert soon.bounding_box()["y"] < page.locator("#homeCalGrid").bounding_box()["y"]
    grid = page.locator("#homeCalGrid .hc-grid").bounding_box()
    assert grid["y"] + grid["height"] <= 844
    soon.locator("button").click()
    assert page.locator(".hc-ev.is-open .hc-ev-title").inner_text() == "오늘 점심 행사" and not errors
    context.close()
    context, page, _ = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": []},
                                 archive={"windowDays": 30, "events": []})
    assert page.locator("#homeCalSoon").is_hidden() and page.locator("#homeCalSoon").inner_text() == ""
    context.close()


def test_a_place_that_already_names_the_room_is_said_once(browser):
    # The lunch concert's location is {"name": "KAIST 문지캠퍼스 L 강의동 로비", "building": "", "room": "L 강의동 로비"}.
    concert = ev("concert", "2026-10-07T12:00:00+09:00", "2026-10-07T13:00:00+09:00", title="런치 콘서트",
                 location={"name": "KAIST 문지캠퍼스 L 강의동 로비", "building": "", "room": "L 강의동 로비"})
    context, page, _ = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": [concert, FORUM]})
    meta = page.locator(".hc-ev-meta").first.inner_text()
    assert meta.count("L 강의동 로비") == 1 and "KAIST 문지캠퍼스" in meta, meta
    context.close()
    # A room that is not part of the name is still added after the building.
    context, page, _ = open_home(browser)
    assert "창의학습관(E11)" in page.locator(".hc-ev-meta").first.inner_text() or "E11 101호" in page.locator(".hc-ev-meta").first.inner_text()
    context.close()


@pytest.mark.parametrize("future, expected", [
    (True, "오늘 일정은 끝났어요 · 다음 10월 7일 (수)"),
    (False, "오늘 일정은 끝났어요"),
])
def test_answer_when_todays_events_have_ended(browser, future, expected):
    events = [ev("breakfast", "2026-10-01T07:00:00+09:00", "2026-10-01T08:00:00+09:00")] + ([FORUM] if future else [])
    context, page, _ = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": events})
    assert answer(page) == expected
    assert dots(page, "2026-10-01") == ["past"]
    context.close()


def test_nothing_scheduled_is_quiet(browser):
    context, page, _ = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": []},
                                 archive={"windowDays": 30, "events": []})
    assert answer(page) == "예정된 꽁밥이 없어요"
    assert page.locator("#homeCalGrid .hc-dot").count() == 0
    assert page.locator(".hc-empty").inner_text() == "일정 없음" and page.locator("#homeCalNext").is_hidden()
    context.close()


def test_markers_live_past_multiple_and_labels(browser):
    live = {"generatedAt": LIVE["generatedAt"], "events": [
        FORUM, MEETUP,
        ev("m1", "2026-10-14T12:00:00+09:00"), ev("m2", "2026-10-14T13:00:00+09:00"), ev("m3", "2026-10-14T18:00:00+09:00")]}
    context, page, _ = open_home(browser, live=live)
    assert dots(page, "2026-10-07") == ["live", "live"]
    assert dots(page, "2026-10-14") == ["live", "live"]
    assert dots(page, "2026-09-29") == ["past"]
    assert dots(page, "2026-10-08") == []
    assert cell(page, "2026-10-14").get_attribute("aria-label") == "10월 14일 수요일, 꽁밥 3개"
    assert cell(page, "2026-09-29").get_attribute("aria-label") == "9월 29일 화요일, 지난 꽁밥 1개"
    live_dot, past_dot = (page.locator(f"{sel}").first.evaluate(
        "el => { const s = getComputedStyle(el); return [s.backgroundColor, s.borderTopStyle]; }")
        for sel in ('#homeCalGrid td[data-date="2026-10-07"] .hc-dot', '#homeCalGrid td[data-date="2026-09-29"] .hc-dot'))
    assert live_dot == [ACCENT, "none"] and past_dot[0] == "rgba(0, 0, 0, 0)" and past_dot[1] == "solid"
    heights = page.locator("#homeCalGrid .hc-marks").evaluate_all("els => [...new Set(els.map(e => e.getBoundingClientRect().height))]")
    assert heights == [5]
    cell(page, "2026-10-14").click()
    assert page.locator(".hc-ev").count() == 3
    context.close()


def test_live_and_archive_rows_are_deduplicated(browser):
    ended = ev("dup", "2026-09-30T12:00:00+09:00", "2026-09-30T13:00:00+09:00", title="중복 없는 행사")
    live = {"generatedAt": LIVE["generatedAt"], "events": [ended, FORUM]}
    archive = {"windowDays": 30, "events": [dict(ended, title="아카이브 사본"), PAST]}
    context, page, _ = open_home(browser, live=live, archive=archive)
    assert dots(page, "2026-09-30") == ["past"]
    cell(page, "2026-09-30").click()
    assert page.locator(".hc-ev-title").all_inner_texts() == ["중복 없는 행사"]
    assert "종료" in page.locator(".hc-ev-clock").first.inner_text()
    context.close()


def test_a_failed_load_is_never_shown_as_an_empty_schedule(browser):
    context, page, _ = open_home(browser, live_status=503)
    module = page.locator("#homeCal")
    assert module.get_attribute("data-state") == "error"
    assert answer(page) == "꽁밥 일정을 불러오지 못했어요"
    text = module.inner_text()
    assert not any(word in text for word in ("일정 없음", "기록 없음", "예정된 꽁밥이 없어요", "오늘은 없어요"))
    assert page.locator("#homeCalGrid .hc-dot").count() == 0 and page.locator("#homeCalDay").is_hidden()
    link = page.locator("#homeCalAll")
    assert link.inner_text() == "꽁밥 페이지" and link.get_attribute("href") == "ggongbab.html#free"
    context.close()


@pytest.mark.parametrize("status, expected", [(503, "지난 기록을 불러오지 못했어요"), (404, "기록 없음")])
def test_past_days_say_what_the_archive_allows(browser, status, expected):
    context, page, _ = open_home(browser, archive_status=status)
    assert page.locator("#homeCal").get_attribute("data-state") == "empty"
    cell(page, "2026-09-28").click()
    assert page.locator(".hc-empty").inner_text() == expected
    context.close()


def test_selected_future_and_past_days(browser):
    context, page, _ = open_home(browser)
    cell(page, "2026-10-03").click()
    assert cell(page, "2026-10-03").get_attribute("aria-selected") == "true"
    assert day_title(page) == "10월 3일 (토)"
    assert page.locator(".hc-empty").inner_text() == "일정 없음"
    assert page.locator("#homeCalLive").inner_text() == "10월 3일 토요일 · 일정 없음"
    assert page.locator(".hc-next-row").count() == 2
    cell(page, "2026-09-28").click()
    assert page.locator(".hc-month-title").inner_text() == "10월"
    assert page.locator(".hc-empty").inner_text() == "기록 없음"
    cell(page, "2026-09-29").click()
    assert page.locator(".hc-ev-title").all_inner_texts() == ["지난 세미나"]
    clock = page.locator(".hc-ev-clock").first.inner_text().split()
    assert clock == ["12:00", "종료"], clock
    context.close()


def test_month_navigation_bounds_and_return_to_today(browser):
    context, page, _ = open_home(browser)
    today_button = page.locator("[data-hc-today]")
    assert today_button.is_hidden()
    page.locator('[data-hc-step="1"]').click()
    assert page.locator(".hc-month-title").inner_text() == "11월" and today_button.is_visible()
    assert page.locator("#homeCalGrid tbody td").first.get_attribute("data-date") == "2026-11-01"
    assert day_title(page) == "10월 7일 (수)"
    page.locator('[data-hc-step="-1"]').click()
    page.locator('[data-hc-step="-1"]').click()
    assert page.locator(".hc-month-title").inner_text() == "9월"
    assert page.locator('[data-hc-step="-1"]').get_attribute("aria-disabled") == "true"
    page.locator('[data-hc-step="-1"]').click(force=True)
    assert page.locator(".hc-month-title").inner_text() == "9월"
    off = page.locator("#homeCalGrid td.is-off")
    assert off.count() >= 1 and off.first.get_attribute("tabindex") is None and off.first.get_attribute("data-date") is None
    assert page.locator('#homeCalGrid td.is-off .hc-dot').count() == 0
    today_button.click()
    assert page.locator(".hc-month-title").inner_text() == "10월" and today_button.is_hidden()
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"
    context.close()


def test_keyboard_follows_the_date_grid_pattern(browser):
    context, page, _ = open_home(browser)
    assert page.locator('#homeCalGrid td[tabindex="0"]').count() == 1
    cell(page, "2026-10-07").focus()

    def active():
        return page.evaluate("document.activeElement.dataset.date")

    for key, expected in (("ArrowRight", "2026-10-08"), ("ArrowDown", "2026-10-15"), ("Home", "2026-10-11"),
                          ("End", "2026-10-17"), ("ArrowUp", "2026-10-10"), ("ArrowLeft", "2026-10-09")):
        page.keyboard.press(key)
        assert active() == expected, key
        assert page.locator('#homeCalGrid td[tabindex="0"]').count() == 1
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"
    page.keyboard.press("PageDown")
    assert active() == "2026-11-09" and page.locator(".hc-month-title").inner_text() == "11월"
    page.keyboard.press("PageUp")
    assert active() == "2026-10-09" and page.locator(".hc-month-title").inner_text() == "10월"
    page.keyboard.press("Enter")
    assert cell(page, "2026-10-09").get_attribute("aria-selected") == "true"
    assert day_title(page) == "10월 9일 (금)"
    page.keyboard.press("ArrowRight")
    page.keyboard.press(" ")
    assert cell(page, "2026-10-10").get_attribute("aria-selected") == "true" and active() == "2026-10-10"
    focus = page.evaluate("getComputedStyle(document.activeElement.querySelector('.hc-num')).outlineStyle")
    assert focus == "solid"
    context.close()



def test_home_and_end_stay_on_a_row_that_already_starts_or_ends_there(browser):
    context, page, _ = open_home(browser)

    def active():
        return page.evaluate("document.activeElement.dataset.date")

    cell(page, "2026-10-04").focus()
    page.keyboard.press("Home")
    assert active() == "2026-10-04"
    page.keyboard.press("End")
    assert active() == "2026-10-10"
    page.keyboard.press("End")
    assert active() == "2026-10-10"
    context.close()

def test_grid_and_rows_expose_their_states(browser):
    context, page, _ = open_home(browser)
    grid = page.locator("#homeCalGrid table")
    assert grid.get_attribute("role") == "grid" and grid.get_attribute("aria-labelledby") == "homeCalMonth"
    assert page.locator('[aria-current="date"]').count() == 1
    assert page.locator("#homeCalLive").get_attribute("aria-live") == "polite"
    for button in page.locator(".hc-nav, [data-hc-today]").all():
        assert button.get_attribute("aria-label") or button.inner_text()
    rows = page.locator(".hc-ev-btn")
    for i in range(rows.count()):
        target = rows.nth(i).get_attribute("aria-controls")
        assert rows.nth(i).get_attribute("aria-expanded") == "false" and page.locator(f"#{target}").is_hidden()
    context.close()


def test_rows_open_inline_one_at_a_time(browser):
    context, page, _ = open_home(browser)
    first, second = page.locator(".hc-ev-btn").nth(0), page.locator(".hc-ev-btn").nth(1)
    first.click()
    detail = page.locator("#" + first.get_attribute("aria-controls"))
    assert first.get_attribute("aria-expanded") == "true" and detail.is_visible()
    text = detail.inner_text()
    assert "12:00–13:00 · 창의학습관(E11) 101호" in text and "출처 · KAIST 메일" in text
    apply = detail.locator("a.hc-ev-apply")
    assert apply.get_attribute("href") == "https://forms.gle/example"
    assert apply.get_attribute("target") == "_blank" and "noopener" in apply.get_attribute("rel")
    second.click()
    assert first.get_attribute("aria-expanded") == "false" and detail.is_hidden()
    assert second.get_attribute("aria-expanded") == "true"
    second.click()
    assert second.get_attribute("aria-expanded") == "false"
    assert not page.locator(".modal, [role=dialog]").count()
    context.close()


def test_links_are_public_only_and_first_come_is_never_inferred(browser):
    private = ev("private", "2026-10-07T12:00:00+09:00", "2026-10-07T13:00:00+09:00", title="커피 나눔",
                 summary="선착순 100명 커피 제공, 소진 시 종료", supply_limited=True, supply_limit_text="선착순 100명",
                 food={"provided": "true", "type": "beverage", "description": "커피"},
                 sources=[{"type": "dooray", "name": "Dooray", "url": "https://nhnent.dooray.com/mail/abc"}],
                 registration={"required": "false", "deadline": None, "url": "https://nhnent.dooray.com/share/x"})
    public = ev("public", "2026-10-07T15:00:00+09:00", title="공개 공지 행사",
                sources=[{"type": "kaist_public", "name": "KAIST", "url": "https://www.kaist.ac.kr/news/1"}])
    context, page, _ = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": [private, public]})
    for button in page.locator(".hc-ev-btn").all():
        button.click()
    hrefs = page.locator("#homeCalDay a").evaluate_all("els => els.map(a => a.href)")
    assert hrefs == ["https://www.kaist.ac.kr/news/1"]
    assert page.locator("#homeCalDay a.hc-ev-link").inner_text().startswith("원문 보기")
    shown = page.locator("#homeCalDay").inner_text()
    assert "선착순" not in shown and "소진" not in shown and "dooray" not in shown.lower()
    assert "confidence" not in page.content()
    context.close()


def test_english_strings(browser):
    context, page, _ = open_home(browser, lang="en")
    assert page.locator(".home-cal-title [data-i18n]").inner_text() == "Free food today"
    assert answer(page) == "None today · next Oct 7 (Wed)"
    assert page.locator("#homeCalGrid thead th").all_inner_texts() == ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    titles = [a.get_attribute("title") for a in page.locator("#homeCalGrid thead abbr").all()]
    assert titles == ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    assert page.locator(".hc-month-title").inner_text() == "October"
    assert day_title(page) == "Oct 7 (Wed)"
    assert page.locator(".hc-ev-time").first.inner_text() == "12:00"
    assert page.locator(".hc-ev-head").first.inner_text() == "Refreshments"
    assert page.locator(".hc-ev-sub").first.inner_text() == "첫수융합포럼 · E11 101호 · Sign-up needed"
    assert page.locator("#homeCalAll").inner_text() == "See all events"
    assert page.locator("#homeCalPublished").inner_text().startswith("Last changed Oct 1 (Thu)")
    page.locator("#langToggle").click()
    assert answer(page) == "오늘은 없어요 · 다음 10월 7일 (수)"
    assert page.locator(".hc-ev-head").first.inner_text() == "다과"
    context.close()


@pytest.mark.parametrize("width, height", [(320, 844), (360, 800), (390, 844)])
def test_phones_put_the_calendar_first_without_overflow(browser, width, height):
    context, page, _ = open_home(browser, size=(width, height))
    box = page.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
      return {overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
              cal: r('#homeCal').top, map: r('.home-map').height, open: r('#homeMapOpen').height,
              menu: r('.home-menu-line').top,
              grid: r('#homeCalGrid .hc-grid'), cell: r('#homeCalGrid td[data-date]'), hero: r('.home-hero').bottom}; }""")
    assert box["overflow"] <= 0
    assert box["hero"] <= box["cal"] < box["menu"]
    assert box["map"] == 0 and box["open"] >= 44
    assert box["grid"]["right"] <= width and box["cell"]["width"] >= (44 if width >= 390 else 36)
    if width >= 360:
        assert box["grid"]["bottom"] <= height
    assert page.locator('[data-banner="today"], #homeFreeStatus, .home-today').count() == 0
    assert page.locator("#homeMenuStatus").count() == 1
    context.close()


def test_desktop_split_keeps_the_grid_compact(browser):
    context, page, _ = open_home(browser, size=(1440, 900))
    box = page.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect();
      const month = document.querySelector('#homeCalGrid');
      return {grid: r('#homeCalGrid .hc-grid'), day: r('#homeCalDay'), map: r('.home-map'), cal: r('#homeCal'),
              open: r('#homeMapOpen'),
              hero: r('.home-hero'), divider: getComputedStyle(month).borderLeftStyle}; }""")
    assert 320 <= box["grid"]["width"] <= 340
    assert box["grid"]["left"] > box["day"]["right"] and box["divider"] == "solid"
    assert box["map"]["top"] < box["cal"]["top"] and abs(box["map"]["top"] - box["hero"]["top"]) < 200
    assert box["map"]["height"] > 200 and box["open"]["height"] == 0
    assert box["grid"]["bottom"] <= 900
    context.close()


def test_no_weight_900_or_decoration_in_the_module(browser):
    context, page, _ = open_home(browser, size=(1440, 900))
    styles = page.locator("#homeCal, #homeCal *").evaluate_all("""els => els.map(el => {
      const s = getComputedStyle(el); return [s.fontWeight, s.boxShadow, s.backgroundImage]; })""")
    assert all(weight != "900" for weight, _, _ in styles)
    assert all(shadow == "none" for _, shadow, _ in styles) and all(image == "none" for _, _, image in styles)
    text = page.locator("#homeCal").inner_text()
    for word in ("실시간", "LIVE", "놓치지", "서둘러", "최신"):
        assert word not in text
    assert re.search(r"[☀-➿\U0001F300-\U0001FAFF]", text) is None
    context.close()


NO_FOOD = {"provided": "unknown", "type": "unknown", "description": ""}
EXPO = ev("expo", "2026-10-01T14:00:00+09:00", "2026-10-01T17:00:00+09:00", title="창업 엑스포", food=NO_FOOD,
          giveaway={"provided": "true", "description": "경품 추첨 (에어팟)"})
TALK = ev("talk", "2026-10-07T18:00:00+09:00", "2026-10-07T20:00:00+09:00", title="토크 콘서트",
          food={"provided": "true", "type": "snack", "description": "샌드위치", "source": "poster"},
          giveaway={"provided": "true", "description": "기념품 증정"})
DRAW = ev("draw", "2026-10-09T23:59:00+09:00", title="설문 경품 추첨",
          food={"provided": "false", "type": "unknown", "description": ""},
          giveaway={"provided": "true", "description": "커피 쿠폰"},
          registration={"required": "true", "deadline": "2026-10-09T23:59:00+09:00", "url": "https://forms.gle/draw"})
PAST_GIFT = ev("past-gift", "2026-09-28T12:00:00+09:00", "2026-09-28T15:00:00+09:00", title="지난 경품 행사",
               food=NO_FOOD, giveaway={"provided": "true", "description": "굿즈"})
GIFT_LIVE = {"generatedAt": LIVE["generatedAt"], "events": [EXPO, FORUM, MEETUP, TALK, DRAW]}
GIFT_ARCHIVE = {"generatedAt": LIVE["generatedAt"], "windowDays": 30, "events": [PAST, PAST_GIFT]}


def gift(page, iso):
    return cell(page, iso).locator(".hc-gift")


def test_a_giveaway_is_marked_but_never_counted(browser):
    context, page, errors = open_home(browser, live=GIFT_LIVE, archive=GIFT_ARCHIVE)
    assert answer(page) == "오늘은 없어요 · 다음 10월 7일 (수)"
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"
    assert dots(page, "2026-10-01") == [] and gift(page, "2026-10-01").count() == 1
    assert cell(page, "2026-10-01").get_attribute("aria-label") == "10월 1일 목요일, 경품 1개"
    assert dots(page, "2026-10-07") == ["live", "live"] and gift(page, "2026-10-07").count() == 0
    assert cell(page, "2026-10-07").get_attribute("aria-label") == "10월 7일 수요일, 꽁밥 3개"
    assert dots(page, "2026-10-09") == [] and gift(page, "2026-10-09").get_attribute("class") == "hc-gift"
    assert dots(page, "2026-09-28") == [] and "is-past" in gift(page, "2026-09-28").get_attribute("class")
    assert cell(page, "2026-09-28").get_attribute("aria-label") == "9월 28일 월요일, 경품 1개"
    assert gift(page, "2026-10-01").get_attribute("aria-hidden") == "true"
    heights = page.locator("#homeCalGrid .hc-marks").evaluate_all("els => [...new Set(els.map(e => e.getBoundingClientRect().height))]")
    assert heights == [5]
    box = gift(page, "2026-10-01").evaluate("""el => { const g = el.getBoundingClientRect(), c = el.closest('td').getBoundingClientRect();
      return g.left >= c.left && g.right <= c.right + 0.5 && g.top >= c.top; }""")
    assert box
    assert page.locator(".hc-next-row").count() == 0
    assert not errors
    context.close()


def test_giveaway_rows_name_no_food_and_lead_with_a_deadline(browser):
    context, page, errors = open_home(browser, live=GIFT_LIVE, archive=GIFT_ARCHIVE)
    cell(page, "2026-10-01").click()
    assert page.locator("#homeCalLive").inner_text() == "10월 1일 목요일 · 경품 1개"
    assert page.locator(".hc-ev-title").all_inner_texts() == ["창업 엑스포"]
    assert page.locator(".hc-ev-time").all_inner_texts() == ["14:00"]
    assert page.locator(".hc-ev-head").all_inner_texts() == ["🎁 경품"]
    assert page.locator(".hc-ev-sub").all_inner_texts() == ["창업 엑스포 · E11 101호"]
    assert "제공" not in page.locator("#homeCalDay").inner_text() and "음식" not in page.locator("#homeCalDay").inner_text()
    page.locator(".hc-ev-btn").click()
    assert "경품 · 경품 추첨 (에어팟)" in page.locator(".hc-ev-detail").inner_text()
    cell(page, "2026-10-07").click()
    assert page.locator(".hc-ev-head").all_inner_texts()[-1] == "샌드위치"
    assert page.locator(".hc-ev-meta").all_inner_texts()[-1].endswith("🎁 경품")
    cell(page, "2026-10-09").click()
    assert page.locator(".hc-ev-time").all_inner_texts() == [""]
    assert page.locator(".hc-ev-head").all_inner_texts() == ["신청 마감 23:59"]
    assert [m.lstrip(" ·") for m in page.locator(".hc-ev-meta").all_inner_texts()] == ["E11 101호 · 🎁 경품 · 신청 필요"]
    page.locator(".hc-ev-btn").click()
    detail = page.locator(".hc-ev-detail").inner_text()
    assert detail.startswith("신청 마감 23:59 · 창의학습관(E11) 101호") and "신청 마감 · " not in detail
    assert page.locator(".hc-ev-detail a.hc-ev-apply").get_attribute("href") == "https://forms.gle/draw"
    emoji = set(re.findall(r"[☀-➿\U0001F300-\U0001FAFF]", page.locator("#homeCal").inner_text()))
    assert emoji == {"🎁"}
    assert not errors
    context.close()


def test_a_giveaway_only_today_does_not_inflate_the_answer(browser):
    lunch = ev("lunch", "2026-10-01T12:00:00+09:00", "2026-10-01T13:00:00+09:00", title="점심 간담회")
    early = ev("early-gift", "2026-10-01T10:00:00+09:00", "2026-10-01T11:00:00+09:00", title="오전 경품", food=NO_FOOD,
               giveaway={"provided": "true", "description": ""})
    live = {"generatedAt": LIVE["generatedAt"], "events": [early, lunch, EXPO]}
    context, page, _ = open_home(browser, live=live)
    assert answer(page) == "오늘 1개 · 12:00부터"
    assert cell(page, "2026-10-01").get_attribute("aria-label") == "10월 1일 목요일, 꽁밥 1개, 경품 2개"
    assert dots(page, "2026-10-01") == ["live"]
    assert page.locator(".hc-ev-title").all_inner_texts() == ["오전 경품", "점심 간담회", "창업 엑스포"]
    context.close()


def test_giveaway_english_strings(browser):
    context, page, _ = open_home(browser, live=GIFT_LIVE, archive=GIFT_ARCHIVE, lang="en")
    assert cell(page, "2026-10-01").get_attribute("aria-label") == "Thursday, October 1, giveaways: 1"
    cell(page, "2026-10-09").click()
    assert page.locator(".hc-ev-head").all_inner_texts() == ["Sign up by 23:59"]
    assert [m.lstrip(" ·") for m in page.locator(".hc-ev-meta").all_inner_texts()] == ["E11 101호 · 🎁 Giveaway · Sign-up needed"]
    page.locator(".hc-ev-btn").click()
    assert "Giveaway: 커피 쿠폰" in page.locator(".hc-ev-detail").inner_text()
    cell(page, "2026-10-07").click()
    assert page.locator(".hc-ev-head").all_inner_texts()[-1].endswith("Sandwiches")
    assert page.locator(".hc-ev-meta").all_inner_texts()[-1].endswith("🎁 Giveaway")
    context.close()


def _month_events(last, first):
    """A lunch on `last` (ended by 13:00), a deadline-only prize draw due at 23:59 that day (listed at
    its deadline, no grace), and a lunch on `first`, the next day."""
    return {"generatedAt": LIVE["generatedAt"], "events": [
        ev("last-lunch", f"{last}T12:00:00+09:00", f"{last}T13:00:00+09:00", title="마지막 날 점심"),
        ev("last-draw", f"{last}T23:59:00+09:00", title="말일 경품 추첨", food=NO_FOOD,
           giveaway={"provided": "true", "description": "커피 쿠폰"},
           registration={"required": "true", "deadline": f"{last}T23:59:00+09:00", "url": "https://forms.gle/draw"}),
        ev("first-lunch", f"{first}T12:00:00+09:00", f"{first}T13:00:00+09:00", title="첫날 점심")]}


@pytest.mark.parametrize("last, first, title_last, title_first, last_label", [
    ("2026-10-31", "2026-11-01", "10월", "11월", "10월 31일 토요일"),
    ("2026-12-31", "2027-01-01", "12월", "1월", "12월 31일 목요일"),
    ("2028-02-29", "2028-03-01", "2월", "3월", "2월 29일 화요일"),
])
def test_the_last_second_and_the_first_second_of_a_month(browser, last, first, title_last, title_first, last_label):
    live = _month_events(last, first)
    context, page, errors = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now=f"{last}T23:59:59+09:00")
    current = page.locator('#homeCalGrid td[aria-current="date"]')
    assert current.count() == 1 and current.get_attribute("data-date") == last
    assert page.locator(".hc-month-title").inner_text() == title_last
    assert cell(page, last).get_attribute("aria-label").startswith(last_label)
    assert answer(page).startswith("오늘 일정은 끝났어요 · 다음 ")
    assert dots(page, last) == ["past"]
    assert gift(page, last).count() == 1 and "is-past" in gift(page, last).get_attribute("class")
    assert page.locator("#homeCalToday").inner_text().startswith(f"{int(last[5:7])}월 {int(last[8:10])}일 (")
    assert day_title(page).startswith(f"{int(first[5:7])}월 {int(first[8:10])}일") and "내일" in day_title(page)
    assert not errors
    context.close()
    context, page, errors = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now=f"{first}T00:00:00+09:00")
    current = page.locator('#homeCalGrid td[aria-current="date"]')
    assert current.count() == 1 and current.get_attribute("data-date") == first
    assert page.locator(".hc-month-title").inner_text() == title_first
    assert answer(page).startswith("오늘 1개 · 12:00부터")
    assert dots(page, first) == ["live"]
    assert page.locator("#homeCalToday").inner_text().startswith(f"{int(first[5:7])}월 {int(first[8:10])}일 (")
    yesterday = cell(page, last)
    assert yesterday.count() == 0 or "is-other" in yesterday.get_attribute("class")
    assert not errors
    context.close()


def test_a_deadline_only_draw_on_the_last_day_is_live_until_its_deadline(browser):
    live = _month_events("2026-10-31", "2026-11-01")
    context, page, _ = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now="2026-10-31T23:58:59+09:00")
    assert gift(page, "2026-10-31").get_attribute("class") == "hc-gift"
    assert answer(page).startswith("오늘 일정은 끝났어요")
    cell(page, "2026-10-31").click()
    heads = page.locator(".hc-ev-head").all_inner_texts()
    meta = [m.lstrip(" ·") for m in page.locator(".hc-ev-meta").all_inner_texts()]
    assert "신청 마감 23:59" in heads and "E11 101호 · 🎁 경품 · 신청 필요" in meta, (heads, meta)
    page.locator("[data-hc-step='1']").click()
    assert page.locator(".hc-month-title").inner_text() == "11월"
    assert cell(page, "2026-11-01").get_attribute("aria-current") is None
    page.locator("[data-hc-step='-1']").click()
    assert page.locator(".hc-month-title").inner_text() == "10월"
    assert cell(page, "2026-10-31").get_attribute("aria-current") == "date"
    context.close()


def test_a_meeting_link_is_join_online_not_a_sign_up(browser):
    zoom = "https://kaist.zoom.us/j/89487469591"
    lecture = ev("lecture", "2026-10-07T12:00:00+09:00", "2026-10-07T13:00:00+09:00", title="노벨상 강연",
                 registration={"required": "true", "deadline": None, "url": zoom})
    context, page, errors = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": [lecture, FORUM]})
    cell(page, "2026-10-07").click()
    lecture_item = page.locator(".hc-ev", has_text="노벨상 강연")
    lecture_row, form_row = lecture_item.locator(".hc-ev-btn"), page.locator(".hc-ev", has_text="첫수융합포럼").locator(".hc-ev-btn")
    lecture_row.click()
    detail = page.locator("#" + lecture_row.get_attribute("aria-controls"))
    assert detail.locator("a.hc-ev-apply").count() == 1
    assert detail.locator("a.hc-ev-apply").get_attribute("href") == zoom
    assert "온라인 참여" in detail.inner_text() and "신청하기" not in detail.inner_text()
    assert "신청 필요" not in lecture_item.locator(".hc-ev-row").inner_text()
    form_row.click()
    form = page.locator("#" + form_row.get_attribute("aria-controls"))
    assert "신청하기" in form.inner_text() and "온라인 참여" not in form.inner_text()
    assert not errors
    context.close()


def test_an_ended_meeting_keeps_no_join_button(browser):
    zoom = "https://kaist.zoom.us/j/89487469591"
    ended = ev("ended-lecture", "2026-09-29T12:00:00+09:00", "2026-09-29T13:00:00+09:00", title="지난 강연",
               registration={"required": "true", "deadline": None, "url": zoom})
    context, page, errors = open_home(browser, archive={"generatedAt": LIVE["generatedAt"], "windowDays": 30, "events": [ended]})
    cell(page, "2026-09-29").click()
    item = page.locator(".hc-ev", has_text="지난 강연")
    row = item.locator(".hc-ev-btn")
    assert "종료" in item.locator(".hc-ev-row").inner_text()
    row.click()
    detail = page.locator("#" + row.get_attribute("aria-controls"))
    assert detail.locator("a.hc-ev-apply").count() == 0 and "온라인 참여" not in detail.inner_text()
    assert not errors
    context.close()


def test_four_or_more_listings_scroll_inside_the_day(browser):
    """Owner 2026-11-05: "4개 이상부터는 스크롤바 … 밑으로 내리도록". Three rows and the top of the fourth
    show; the rest scrolls inside the day; an opened row keeps the box's height; three rows never scroll."""
    rows = [ev(f"talk{i}", f"2026-10-01T{10 + i}:00:00+09:00", f"2026-10-01T{10 + i}:50:00+09:00", title=f"세미나 {i}")
            for i in range(5)]
    for size in ((390, 844), (1440, 900)):
        context, page, errors = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": rows}, size=size)
        box = page.locator("#homeCalDay .hc-events-scroll")
        assert box.count() == 1
        m = box.evaluate("""b => { const r = b.getBoundingClientRect(), rows = [...b.querySelectorAll('.hc-ev')];
          const top = i => rows[i].getBoundingClientRect().top - r.top, bottom = i => rows[i].getBoundingClientRect().bottom - r.top;
          return {client: b.clientHeight, scroll: b.scrollHeight, overflow: getComputedStyle(b).overflowY,
                  third: bottom(2), fourthTop: top(3), fourthBottom: bottom(3), n: rows.length}; }""")
        assert m["n"] == 5 and m["overflow"] == "auto" and m["scroll"] > m["client"], m
        assert m["third"] <= m["client"] + 1 and m["fourthTop"] < m["client"] < m["fourthBottom"], m
        before = m["client"]
        page.locator(".hc-ev-btn").first.click()
        assert box.evaluate("b => b.clientHeight") == before
        box.evaluate("b => b.scrollTop = b.scrollHeight")
        assert page.locator(".hc-ev").nth(4).is_visible()
        assert not [e for e in errors if "fitScroll" in e or "maxHeight" in e], errors
        context.close()
    three = {"generatedAt": LIVE["generatedAt"], "events": rows[:3]}
    context, page, _ = open_home(browser, live=three)
    assert page.locator("#homeCalDay .hc-events-scroll").count() == 0 and page.locator(".hc-ev").count() == 3
    context.close()


def test_remaining_listings_come_first_and_ended_ones_follow_by_time(browser):
    """Owner 2026-11-25: ended listings at the top pushed the remaining ones below the fold of the
    day's scroll box. On the selected day the remaining ones come first by time, the ended ones after
    them by time; the box still starts scrolling at four. A past day keeps plain time order."""
    today = [ev("early", "2026-10-01T05:00:00+09:00", title="새벽 간식"),
             ev("lunch", "2026-10-01T12:00:00+09:00", "2026-10-01T13:00:00+09:00", title="점심 간담회"),
             ev("breakfast", "2026-10-01T07:00:00+09:00", "2026-10-01T08:00:00+09:00", title="아침 세미나"),
             ev("brunch", "2026-10-01T10:00:00+09:00", "2026-10-01T11:00:00+09:00", title="브런치 토크"),
             ev("coffee", "2026-10-01T08:00:00+09:00", "2026-10-01T08:30:00+09:00", title="커피 모임")]
    past = [ev("late", "2026-09-29T18:00:00+09:00", "2026-09-29T19:00:00+09:00", title="저녁 세미나"),
            ev("morning", "2026-09-29T09:00:00+09:00", "2026-09-29T10:00:00+09:00", title="아침 강연")]
    for size in ((390, 844), (360, 800)):
        context, page, errors = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": today},
                                          archive={"generatedAt": LIVE["generatedAt"], "windowDays": 30, "events": past},
                                          size=size)
        assert answer(page) == "오늘 2개 · 10:00부터"
        assert page.locator(".hc-ev-title").all_inner_texts() == ["브런치 토크", "점심 간담회", "새벽 간식", "아침 세미나", "커피 모임"]
        assert page.locator(".hc-ev-time").all_inner_texts() == ["10:00", "12:00", "05:00", "07:00", "08:00"]
        assert [page.locator(".hc-ev").nth(i).evaluate("el => el.classList.contains('is-past')") for i in range(5)] == [
            False, False, True, True, True]
        box = page.locator("#homeCalDay .hc-events-scroll")
        assert box.count() == 1
        shown = box.evaluate("""b => { const r = b.getBoundingClientRect();
          return [...b.querySelectorAll('.hc-ev:not(.is-past)')].map(e => e.getBoundingClientRect().bottom - r.top <= b.clientHeight + 1); }""")
        assert shown == [True, True]
        cell(page, "2026-09-29").click()
        assert page.locator(".hc-ev-title").all_inner_texts() == ["아침 강연", "저녁 세미나"]
        assert not errors
        context.close()


@pytest.mark.parametrize("width, height", [(320, 844), (360, 800), (390, 844), (520, 900)])
def test_phone_tap_targets_are_44_px_and_the_rows_keep_their_place(browser, width, height):
    """Owner 2026-11-25: on phones the month arrows and the "전체 일정 보기" link are 44 px tap targets,
    grown by an invisible hit area; the month bar and the foot keep the height they had."""
    context, page, _ = open_home(browser, size=(width, height))
    m = page.evaluate("""() => { const r = e => e.getBoundingClientRect(), all = document.getElementById('homeCalAll');
      const foot = r(document.querySelector('.home-cal-foot')), card = r(document.getElementById('homeCal'));
      return {navs: [...document.querySelectorAll('.hc-nav')].map(e => [r(e).width, r(e).height]),
              month: r(document.querySelector('.hc-month')).height, all: [r(all).width, r(all).height],
              allTop: r(all).top - foot.top, allBottom: card.bottom - r(all).bottom,
              fontSize: getComputedStyle(all).fontSize, overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }""")
    assert len(m["navs"]) == 2 and all(w >= 44 and h >= 44 for w, h in m["navs"]), m
    assert m["all"][1] >= 44 and m["fontSize"] == "13px", m
    assert m["month"] <= 36.5 and m["allTop"] >= 0 and m["allBottom"] >= 0 and m["overflow"] <= 0, m
    context.close()
