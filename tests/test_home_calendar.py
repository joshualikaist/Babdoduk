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
NOW = "2026-10-01T09:00:00+09:00"   # a Thursday; October 2026 starts on a Thursday
ACCENT = "rgb(190, 24, 93)"   # --color-accent #be185d (brand pink since 2026-10-13)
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
            return route.fulfill(status=404, body="")   # cafeteria and magazine are not under test here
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
    assert math["oct"] == ["2026-09-27", "2026-10-31", 5]     # starts Thursday: 4 leading days, none after
    assert math["nov"] == ["2026-11-01", "2026-12-05", 5]     # starts on a Sunday: no leading overflow
    assert math["aug"] == ["2026-07-26", "2026-09-05", 6]     # starts on a Saturday: 6 leading days, 6 rows
    assert math["feb26"] == ["2026-02-01", "2026-02-28", 4]   # Sunday start, 28 days: exactly 4 rows
    assert math["feb28"] == ["2028-01-30", "2028-03-04", 5]   # leap-year February
    assert math["feb28Has29"] and math["after29"] == "2028-03-01"
    assert math["columnsOk"]                                   # column 0 is always a Sunday
    assert math["days"] == [28, 28, 29, 29, 28, 31]            # 2000 leap, 2100 not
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
    page.locator("[data-hc-step='1']").click()                        # November starts on a Sunday
    assert page.locator(".hc-month-title").inner_text() == "11월"
    first = page.locator("#homeCalGrid tbody td").first
    assert first.get_attribute("data-date") == "2026-11-01" and "is-other" not in first.get_attribute("class")
    last = page.locator("#homeCalGrid tbody td").last
    assert last.get_attribute("data-date") == "2026-12-05" and "is-other" in last.get_attribute("class")
    rows = page.evaluate("Array.from(document.querySelectorAll('#homeCalGrid tbody tr'), r => r.cells.length)")
    assert rows == [7] * 5
    context.close()


@pytest.mark.parametrize("tz, now, today", [
    ("America/Los_Angeles", "2026-10-01T08:00:00+09:00", "2026-10-01"),   # still Sep 30 in LA
    ("Pacific/Kiritimati", "2026-09-30T23:30:00+09:00", "2026-09-30"),    # already Oct 1 at UTC+14
    ("UTC", "2026-10-01T00:05:00+09:00", "2026-10-01"),                   # just after midnight KST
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
    assert page.locator("#homeCalNext").is_hidden()        # nothing after the selected day
    # The row carries no date: the panel heading says it once.
    assert "10월 7일" not in page.locator(".hc-ev-btn").first.inner_text()
    # Today stays selectable.
    today.click()
    assert today.get_attribute("aria-selected") == "true" and page.locator(".hc-empty").inner_text() == "일정 없음"
    assert page.locator(".hc-next-row").count() == 2       # the next dates are one tap away
    context.close()


def test_today_with_events_is_selected_and_counted(browser):
    live = {"generatedAt": LIVE["generatedAt"], "events": [
        ev("lunch", "2026-10-01T12:00:00+09:00", "2026-10-01T13:00:00+09:00", title="점심 간담회"),
        ev("tea", "2026-10-01T15:00:00+09:00", "2026-10-01T16:00:00+09:00", title="티타임"),
        ev("review", "2026-10-01T10:00:00+09:00", needs_review=True, title="검토 중"),
        ev("unknown", "2026-10-01T11:00:00+09:00", food={"provided": "unknown"}, title="음식 미확인"),
        FORUM]}
    context, page, _ = open_home(browser, live=live)
    assert answer(page) == "오늘 2개 · 12:00부터"          # only public rows count
    assert page.locator("#homeCal").get_attribute("data-state") == "ready"
    today = cell(page, "2026-10-01")
    assert today.get_attribute("aria-selected") == "true" and today.get_attribute("aria-current") == "date"
    style = today.locator(".hc-num").evaluate("el => { const s = getComputedStyle(el); return [s.backgroundColor, s.color]; }")
    assert style[0] == ACCENT                               # today + selected: accent disc
    assert day_title(page) == "10월 1일 (목) 오늘"
    assert page.locator(".hc-ev-title").all_inner_texts() == ["점심 간담회", "티타임"]
    assert page.locator(".hc-next-row .hc-next-title").all_inner_texts() == ["첫수융합포럼"]
    assert page.locator(".hc-next-row .hc-next-dish").all_inner_texts() == ["다과"]   # the dish leads (2026-11-05)
    cell(page, "2026-10-07").click()
    selected = cell(page, "2026-10-07").locator(".hc-num").evaluate("el => getComputedStyle(el).backgroundColor")
    ring = today.locator(".hc-num").evaluate("el => [getComputedStyle(el).backgroundColor, getComputedStyle(el).borderTopColor]")
    assert selected == INK                                  # selected: ink disc
    assert ring == ["rgba(0, 0, 0, 0)", ACCENT]             # today alone: accent ring only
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
    assert dots(page, "2026-10-14") == ["live", "live"]          # never more than two
    assert dots(page, "2026-09-29") == ["past"]                  # a retained record
    assert dots(page, "2026-10-08") == []
    assert cell(page, "2026-10-14").get_attribute("aria-label") == "10월 14일 수요일, 꽁밥 3개"
    assert cell(page, "2026-09-29").get_attribute("aria-label") == "9월 29일 화요일, 지난 꽁밥 1개"
    live_dot, past_dot = (page.locator(f"{sel}").first.evaluate(
        "el => { const s = getComputedStyle(el); return [s.backgroundColor, s.borderTopStyle]; }")
        for sel in ('#homeCalGrid td[data-date="2026-10-07"] .hc-dot', '#homeCalGrid td[data-date="2026-09-29"] .hc-dot'))
    assert live_dot == [ACCENT, "none"] and past_dot[0] == "rgba(0, 0, 0, 0)" and past_dot[1] == "solid"
    # Marker slots are reserved on every day, so data never shifts the grid.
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
    assert page.locator(".hc-ev-title").all_inner_texts() == ["중복 없는 행사"]   # once, the live copy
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
    assert page.locator("#homeCal").get_attribute("data-state") == "empty"   # the live schedule still loads
    cell(page, "2026-09-28").click()                                  # a visible overflow day, no record
    assert page.locator(".hc-empty").inner_text() == expected
    context.close()


def test_selected_future_and_past_days(browser):
    context, page, _ = open_home(browser)
    cell(page, "2026-10-03").click()
    assert cell(page, "2026-10-03").get_attribute("aria-selected") == "true"
    assert day_title(page) == "10월 3일 (토)"
    assert page.locator(".hc-empty").inner_text() == "일정 없음"
    assert page.locator("#homeCalLive").inner_text() == "10월 3일 토요일 · 일정 없음"
    assert page.locator(".hc-next-row").count() == 2                 # 10/7 is after the selected day
    cell(page, "2026-09-28").click()                                  # an overflow day of September
    assert page.locator(".hc-month-title").inner_text() == "10월"     # a visible overflow day keeps the month
    assert page.locator(".hc-empty").inner_text() == "기록 없음"
    cell(page, "2026-09-29").click()
    assert page.locator(".hc-ev-title").all_inner_texts() == ["지난 세미나"]
    clock = page.locator(".hc-ev-clock").first.inner_text().split()
    assert clock == ["12:00", "종료"], clock                         # the time column says it ended
    context.close()


def test_month_navigation_bounds_and_return_to_today(browser):
    context, page, _ = open_home(browser)
    today_button = page.locator("[data-hc-today]")
    assert today_button.is_hidden()
    page.locator('[data-hc-step="1"]').click()
    assert page.locator(".hc-month-title").inner_text() == "11월" and today_button.is_visible()
    assert page.locator("#homeCalGrid tbody td").first.get_attribute("data-date") == "2026-11-01"   # starts on a Sunday
    assert day_title(page) == "10월 7일 (수)"      # the selection is kept
    page.locator('[data-hc-step="-1"]').click()
    page.locator('[data-hc-step="-1"]').click()
    assert page.locator(".hc-month-title").inner_text() == "9월"
    # The retained window starts 30 days before today: earlier days are inert and cannot be focused.
    assert page.locator('[data-hc-step="-1"]').get_attribute("aria-disabled") == "true"
    page.locator('[data-hc-step="-1"]').click(force=True)                   # a disabled arrow does nothing
    assert page.locator(".hc-month-title").inner_text() == "9월"
    off = page.locator("#homeCalGrid td.is-off")
    assert off.count() >= 1 and off.first.get_attribute("tabindex") is None and off.first.get_attribute("data-date") is None
    assert page.locator('#homeCalGrid td.is-off .hc-dot').count() == 0
    today_button.click()
    assert page.locator(".hc-month-title").inner_text() == "10월" and today_button.is_hidden()
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"   # the default policy again
    context.close()


def test_keyboard_follows_the_date_grid_pattern(browser):
    context, page, _ = open_home(browser)
    assert page.locator('#homeCalGrid td[tabindex="0"]').count() == 1
    cell(page, "2026-10-07").focus()

    def active():
        return page.evaluate("document.activeElement.dataset.date")

    # Home = the row's Sunday, End = the row's Saturday.
    for key, expected in (("ArrowRight", "2026-10-08"), ("ArrowDown", "2026-10-15"), ("Home", "2026-10-11"),
                          ("End", "2026-10-17"), ("ArrowUp", "2026-10-10"), ("ArrowLeft", "2026-10-09")):
        page.keyboard.press(key)
        assert active() == expected, key
        assert page.locator('#homeCalGrid td[tabindex="0"]').count() == 1
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"    # moving is not selecting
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
    assert focus == "solid"                                   # focus-visible ring
    context.close()



def test_home_and_end_stay_on_a_row_that_already_starts_or_ends_there(browser):
    context, page, _ = open_home(browser)

    def active():
        return page.evaluate("document.activeElement.dataset.date")

    cell(page, "2026-10-04").focus()                  # a Sunday
    page.keyboard.press("Home")
    assert active() == "2026-10-04"
    page.keyboard.press("End")
    assert active() == "2026-10-10"                   # the Saturday of the same row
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
    assert hrefs == ["https://www.kaist.ac.kr/news/1"]                   # the public notice only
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
    assert box["hero"] <= box["cal"] < box["menu"]      # copy, calendar, cafeteria
    assert box["map"] == 0 and box["open"] >= 44        # owner 2026-11-04: phones get the 지도 보기 button only
    # 44 px targets at phone width; at 320 px (small phones, 400% zoom) still well above WCAG's 24 px.
    assert box["grid"]["right"] <= width and box["cell"]["width"] >= (44 if width >= 390 else 36)
    if width >= 360:
        assert box["grid"]["bottom"] <= height                             # the whole month in the first screen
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
    assert box["map"]["height"] > 200 and box["open"]["height"] == 0       # the map beside the copy, no button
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
    assert re.search(r"[☀-➿\U0001F300-\U0001FAFF]", text) is None   # no emoji
    context.close()


# Giveaways (owner decisions 2026-10-14): listed with a 🎁 marker, never counted as free food.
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
    # Today has only a giveaway: the answer and the default day still speak of free food.
    assert answer(page) == "오늘은 없어요 · 다음 10월 7일 (수)"
    assert cell(page, "2026-10-07").get_attribute("aria-selected") == "true"
    assert dots(page, "2026-10-01") == [] and gift(page, "2026-10-01").count() == 1
    assert cell(page, "2026-10-01").get_attribute("aria-label") == "10월 1일 목요일, 경품 1개"
    # Food with a gift is free food: a dot and the count, no separate gift marker on the date.
    assert dots(page, "2026-10-07") == ["live", "live"] and gift(page, "2026-10-07").count() == 0
    assert cell(page, "2026-10-07").get_attribute("aria-label") == "10월 7일 수요일, 꽁밥 3개"
    # A deadline-only draw and a past giveaway: markers only, a muted one for the past.
    assert dots(page, "2026-10-09") == [] and gift(page, "2026-10-09").get_attribute("class") == "hc-gift"
    assert dots(page, "2026-09-28") == [] and "is-past" in gift(page, "2026-09-28").get_attribute("class")
    assert cell(page, "2026-09-28").get_attribute("aria-label") == "9월 28일 월요일, 경품 1개"
    assert gift(page, "2026-10-01").get_attribute("aria-hidden") == "true"
    # The marker is outside the reserved free-food slot: the grid does not move.
    heights = page.locator("#homeCalGrid .hc-marks").evaluate_all("els => [...new Set(els.map(e => e.getBoundingClientRect().height))]")
    assert heights == [5]
    box = gift(page, "2026-10-01").evaluate("""el => { const g = el.getBoundingClientRect(), c = el.closest('td').getBoundingClientRect();
      return g.left >= c.left && g.right <= c.right + 0.5 && g.top >= c.top; }""")
    assert box
    # 다가오는 꽁밥 is free food only.
    assert page.locator(".hc-next-row").count() == 0                     # nothing after 10/7 but the draw
    assert not errors
    context.close()


def test_giveaway_rows_name_no_food_and_lead_with_a_deadline(browser):
    context, page, errors = open_home(browser, live=GIFT_LIVE, archive=GIFT_ARCHIVE)
    cell(page, "2026-10-01").click()
    assert page.locator("#homeCalLive").inner_text() == "10월 1일 목요일 · 경품 1개"
    assert page.locator(".hc-ev-title").all_inner_texts() == ["창업 엑스포"]
    assert page.locator(".hc-ev-time").all_inner_texts() == ["14:00"]
    assert page.locator(".hc-ev-head").all_inner_texts() == ["🎁 경품"]   # a giveaway names no dish
    assert page.locator(".hc-ev-sub").all_inner_texts() == ["창업 엑스포 · E11 101호"]
    assert "제공" not in page.locator("#homeCalDay").inner_text() and "음식" not in page.locator("#homeCalDay").inner_text()
    page.locator(".hc-ev-btn").click()
    assert "경품 · 경품 추첨 (에어팟)" in page.locator(".hc-ev-detail").inner_text()
    # Food and a gift: both, in that order.
    cell(page, "2026-10-07").click()
    assert page.locator(".hc-ev-head").all_inner_texts()[-1] == "샌드위치"
    assert page.locator(".hc-ev-meta").all_inner_texts()[-1].endswith("🎁 경품")
    # A deadline-only giveaway: its time is the sign-up deadline, never an event time, said once.
    cell(page, "2026-10-09").click()
    assert page.locator(".hc-ev-time").all_inner_texts() == [""]        # no event time, the deadline leads
    assert page.locator(".hc-ev-head").all_inner_texts() == ["신청 마감 23:59"]
    assert [m.lstrip(" ·") for m in page.locator(".hc-ev-meta").all_inner_texts()] == ["E11 101호 · 🎁 경품 · 신청 필요"]
    page.locator(".hc-ev-btn").click()
    detail = page.locator(".hc-ev-detail").inner_text()
    assert detail.startswith("신청 마감 23:59 · 창의학습관(E11) 101호") and "신청 마감 · " not in detail
    assert page.locator(".hc-ev-detail a.hc-ev-apply").get_attribute("href") == "https://forms.gle/draw"
    # The only emoji the module ever shows is the gift, and only for a giveaway.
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
    assert answer(page) == "오늘 1개 · 12:00부터"                       # the meal only, from its own time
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
    assert page.locator(".hc-ev-head").all_inner_texts()[-1].endswith("Sandwiches")   # the dish, in English too
    assert page.locator(".hc-ev-meta").all_inner_texts()[-1].endswith("🎁 Giveaway")
    context.close()


# Month, year and leap-day boundaries under fixed KST clocks (stage 5 date scenarios).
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
    ("2028-02-29", "2028-03-01", "2월", "3월", "2월 29일 화요일"),        # a leap day
])
def test_the_last_second_and_the_first_second_of_a_month(browser, last, first, title_last, title_first, last_label):
    live = _month_events(last, first)
    # 23:59:59 on the last day: still that day and month. The lunch is over, the draw closes at 23:59:00
    # and is past too, the next day's lunch is next.
    context, page, errors = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now=f"{last}T23:59:59+09:00")
    current = page.locator('#homeCalGrid td[aria-current="date"]')
    assert current.count() == 1 and current.get_attribute("data-date") == last
    assert page.locator(".hc-month-title").inner_text() == title_last
    assert cell(page, last).get_attribute("aria-label").startswith(last_label)
    assert answer(page).startswith("오늘 일정은 끝났어요 · 다음 ")
    assert dots(page, last) == ["past"]
    assert gift(page, last).count() == 1 and "is-past" in gift(page, last).get_attribute("class")   # the draw closed at 23:59:00
    assert page.locator("#homeCalToday").inner_text().startswith(f"{int(last[5:7])}월 {int(last[8:10])}일 (")
    # (When the next event is in the next month, the default day panel shows it while the grid keeps today's
    # month: the approved default in js/home-calendar.js, not a lost selection.)
    assert day_title(page).startswith(f"{int(first[5:7])}월 {int(first[8:10])}일") and "내일" in day_title(page)
    assert not errors
    context.close()
    # One second later it is the next day and, across a month, the next month: today moves, the title follows.
    context, page, errors = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now=f"{first}T00:00:00+09:00")
    current = page.locator('#homeCalGrid td[aria-current="date"]')
    assert current.count() == 1 and current.get_attribute("data-date") == first
    assert page.locator(".hc-month-title").inner_text() == title_first
    assert answer(page).startswith("오늘 1개 · 12:00부터")
    assert dots(page, first) == ["live"]
    assert page.locator("#homeCalToday").inner_text().startswith(f"{int(first[5:7])}월 {int(first[8:10])}일 (")
    yesterday = cell(page, last)           # November starts on a Sunday, so October 31 is not on its grid
    assert yesterday.count() == 0 or "is-other" in yesterday.get_attribute("class")
    assert not errors
    context.close()


def test_a_deadline_only_draw_on_the_last_day_is_live_until_its_deadline(browser):
    live = _month_events("2026-10-31", "2026-11-01")
    context, page, _ = open_home(browser, live=live, archive={"windowDays": 30, "events": []}, now="2026-10-31T23:58:59+09:00")
    assert gift(page, "2026-10-31").get_attribute("class") == "hc-gift"                 # not yet past
    assert answer(page).startswith("오늘 일정은 끝났어요")                                # the draw is never counted
    cell(page, "2026-10-31").click()
    heads = page.locator(".hc-ev-head").all_inner_texts()
    meta = [m.lstrip(" ·") for m in page.locator(".hc-ev-meta").all_inner_texts()]
    assert "신청 마감 23:59" in heads and "E11 101호 · 🎁 경품 · 신청 필요" in meta, (heads, meta)
    # Navigating into the next month and back keeps today marked on the last day.
    page.locator("[data-hc-step='1']").click()
    assert page.locator(".hc-month-title").inner_text() == "11월"
    assert cell(page, "2026-11-01").get_attribute("aria-current") is None
    page.locator("[data-hc-step='-1']").click()
    assert page.locator(".hc-month-title").inner_text() == "10월"
    assert cell(page, "2026-10-31").get_attribute("aria-current") == "date"
    context.close()


def test_a_meeting_link_is_join_online_not_a_sign_up(browser):
    # The parser read a lecture's Zoom address as "register here" and marked sign-up required.
    zoom = "https://kaist.zoom.us/j/89487469591"
    lecture = ev("lecture", "2026-10-07T12:00:00+09:00", "2026-10-07T13:00:00+09:00", title="노벨상 강연",
                 registration={"required": "true", "deadline": None, "url": zoom})
    context, page, errors = open_home(browser, live={"generatedAt": LIVE["generatedAt"], "events": [lecture, FORUM]})
    cell(page, "2026-10-07").click()
    # Both start at 12:00, so pick the rows by title, not by position.
    # The row's button carries no text (it covers the row and is named by the title): find the row.
    lecture_item = page.locator(".hc-ev", has_text="노벨상 강연")
    lecture_row, form_row = lecture_item.locator(".hc-ev-btn"), page.locator(".hc-ev", has_text="첫수융합포럼").locator(".hc-ev-btn")
    lecture_row.click()
    detail = page.locator("#" + lecture_row.get_attribute("aria-controls"))
    assert detail.locator("a.hc-ev-apply").count() == 1
    assert detail.locator("a.hc-ev-apply").get_attribute("href") == zoom
    assert "온라인 참여" in detail.inner_text() and "신청하기" not in detail.inner_text()
    assert "신청 필요" not in lecture_item.locator(".hc-ev-row").inner_text()
    # A real form stays a sign-up.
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
        assert m["third"] <= m["client"] + 1 and m["fourthTop"] < m["client"] < m["fourthBottom"], m   # a peek of the fourth
        before = m["client"]
        page.locator(".hc-ev-btn").first.click()                       # an opened row scrolls inside
        assert box.evaluate("b => b.clientHeight") == before
        box.evaluate("b => b.scrollTop = b.scrollHeight")
        assert page.locator(".hc-ev").nth(4).is_visible()
        # (the harness answers the cafeteria and map data with an empty 404, which other modules report)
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
