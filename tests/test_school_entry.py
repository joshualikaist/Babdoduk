"""The root offers a school picker. Existing KAIST links still resolve directly."""
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://campus.invalid/"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        yield chrome
        chrome.close()


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_school_entry(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 844})
    page.set_default_timeout(4000)
    errors, feeds = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != "campus.invalid":
            return route.abort()
        if url.path.startswith(("/data/kaist-menu/", "/data/ggongbab/", "/data/campus/",
                                "/data/foods/campus-kiosk", "/data/foods/nearby-menus")):
            feeds.append(url.path)
            return route.fulfill(status=503, body="")
        path = (ROOT / (url.path.lstrip("/") or "index.html")).resolve()
        if ROOT in path.parents and path.is_file():
            return route.fulfill(path=str(path))
        return route.abort()

    page.route("**/*", serve)
    page.clock.set_fixed_time("2026-12-29T12:00:00+09:00")
    page.goto(BASE)
    assert page.inner_text("h1") == "학교를 선택하세요"
    page.click("#langToggle")
    assert page.inner_text("h1") == "Choose your school"
    page.focus('#schoolPicker a[href="/?school=cnu"]')
    page.keyboard.press("Enter")
    page.wait_for_selector(".school-cnu #homeTitle")
    page.goto(BASE)
    assert "CNU" in page.inner_text("h1")
    assert page.locator("#cnuLocal").count() == 0
    for selector in ("#homeCalGrid td", ".home-hero", ".home-actions", "#homeMenuStatus", ".site-footer"):
        assert page.locator(selector).first.is_visible()
    assert not page.locator("#navMy").count()
    assert page.is_visible("#navDrawerToggle" if width == 360 else "#siteNavLinks")
    if width == 360:
        page.click("#homeMapOpen")
    page.wait_for_selector(".home-map-note select")
    assert page.locator(".home-map-note option").count() == 64
    for code, name in (("N13-1", "Veterinary Medicine"), ("E10-1", "Agriculture and Life Sciences")):
        page.select_option(".home-map-note select", code)
        page.locator(f'.home-map-pin[data-codes="{code}"]').click()
        assert name in page.inner_text("#homeMapCard")
        assert "campusmap03.pdf" in page.get_attribute("#homeMapCard a", "href")
    page.select_option(".home-map-note select", "W8-2")
    page.click('.home-map-pin[data-codes="W8-2"]')
    assert page.get_attribute("#homeMapCard a", "href") == "https://mobileadmin.cnu.ac.kr/food/index.jsp"
    page.select_option(".home-map-note select", "E9")
    page.locator(".home-map-pin").click()
    assert "Student Hall 4" in page.inner_text("#homeMapCard")
    page.click("#homeMapCard a")
    page.wait_for_selector("#foodHubMenu")
    assert "school=cnu" in page.url
    assert page.is_visible("#cnuSource") and not page.is_visible("#cnuReview")
    assert page.get_attribute("#cnuSource", "href").startswith("https://mobileadmin.cnu.ac.kr/")
    page.click("#foodHubTabFree")
    assert page.is_visible("#cnuFreeExtras")
    assert page.locator("#cnuFreeExtras a[href^='https://plus.cnu.ac.kr/']").count() == 1
    page.click(".gg-choose-link")
    page.wait_for_selector("#pickApp")
    page.click("#schoolTools summary")
    page.click("#dishDraw")
    page.wait_for_selector("#dishDraw:enabled")
    assert page.inner_text("#dishResult") and "Could not" not in page.inner_text("#dishResult")
    page.fill("#schoolSplit input[name=total]", "10001")
    page.click("#schoolSplit button")
    assert page.inner_text("#schoolSplit output") == "₩5,001 + ₩5,000"
    page.locator(".site-footer a[href='mukbang.html?school=cnu']").click()
    page.wait_for_url("**/mukbang.html?school=cnu")
    page.click("#navHome")
    page.wait_for_selector(".school-cnu #homeCal")
    assert not feeds
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click(".school-change")
    page.click('#schoolPicker a[href="/?school=kaist"]')
    page.wait_for_selector("#homeTitle")
    page.goto(BASE)
    assert page.is_visible("#homeCal")
    page.click(".school-change")
    page.wait_for_selector("#schoolPicker")
    page.goto(BASE + "?school=unknown")
    assert page.is_visible("#schoolPicker")
    page.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw Error('blocked'); } });")
    page.goto(BASE)
    assert page.is_visible("#schoolPicker")
    page.click('#schoolPicker a[href="/?school=cnu"]')
    page.wait_for_selector(".school-cnu #homeTitle")
    assert not errors
    page.close()


# Exercise scripts/cnu_preview.py without a live site or the operator's prototype.
@pytest.fixture
def generation(tmp_path):
    import json
    import cnu_preview as preview

    week = {"school": "cnu", "checkedAt": "2026-12-28T18:00:00+09:00", "days": [
        {"date": "2026-12-29", "url": preview.MEALS + "2026.12.29", "rows": [
            {"name": "제4학생회관", "label": "정식", "meal": "중식", "audience": "학생",
             "items": ["비빔밥", "김치"], "extra": "local-field"}]},
        {"date": "2026-12-30", "url": preview.MEALS + "2026.12.30", "rows": []}]}
    events, sources = [], {}
    for i in range(11):
        no = str(i + 1)
        title = "점심 행사 " + no + "</script><script>window.injected=true</script>"
        sources[no] = {"title": title, "body": "간식 제공. local-body"}
        events.append(dict(notice_no=no, title=title, school="충남대학교", event_date="2026-12-29" if i else
                           "2026-12-28", venue="도서관 강당", campus="대덕캠퍼스", posted="2026-12-15",
                           reasons=["검토 필요", "Review required"], source_url=preview.BOARD + no,
                           quote_field="body", quote="간식 제공", needs_review=True, status="free"))
    for name, value in [("cnu-week", week), ("sources", sources), ("cnu-review", events)]:
        (tmp_path / (name + ".json")).write_text(json.dumps(value), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("key,value", [
    ("source_url", "https://invalid.example/"), ("needs_review", False), ("school", "KAIST"),
    ("event_date", None), ("quote", "없는 문구"), ("notice_no", "2"), ("status", "approved")
])
def test_reject_invalid_cnu_review(generation, key, value):
    import json
    import cnu_preview as preview

    path = generation / "cnu-review.json"
    rows = preview.read(path)
    rows[0][key] = value
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError):
        preview.render(generation)


def test_local_cnu_flow(browser, generation):
    import cnu_preview as preview

    html = preview.render(generation, "ggongbab.html")
    assert "local-field" not in html and "local-body" not in html
    page = browser.new_page(viewport={"width": 360, "height": 800}, timezone_id="America/New_York")
    page.set_default_timeout(4000)
    page.clock.set_fixed_time("2026-12-28T15:05:00Z")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != "127.0.0.1":
            return route.abort()
        if url.path in ("/", "/ggongbab.html"):
            view = html if url.path != "/" else preview.render(generation)
            return route.fulfill(body=view, content_type="text/html; charset=utf-8")
        path = (ROOT / url.path.lstrip("/")).resolve()
        if ROOT in path.parents and path.is_file():
            return route.fulfill(path=str(path))
        return route.abort()

    page.route("**/*", serve)
    page.goto("http://127.0.0.1:8129/?school=cnu")
    assert page.inner_text("#homeMenuStatus [data-home-headline]") == "오늘 1곳"
    assert "점심 행사" not in page.content()
    page.click("#homeMenuStatus")
    page.wait_for_selector("#foodHubMenu .km-card")
    assert not page.evaluate("!!window.injected")
    assert page.get_attribute(".km-day[aria-pressed=true]", "data-km-date") == "2026-12-29"
    page.click("#cnuPick")
    assert "비빔밥" in page.inner_text("#cnuPicked")
    page.click(".km-fav")
    assert page.evaluate("localStorage.getItem('babdoduk-menu-favorites')") is None
    assert "cnu-E9" in page.evaluate("localStorage.getItem('babdoduk-menu-favorites-cnu')")
    page.click(".cnu-map-link")
    page.wait_for_selector("#homeMapDialog[open] .home-map-pin")
    assert page.input_value(".home-map-note select") == "E9"
    page.click(".home-map-pin")
    page.click("#homeMapCard a")
    page.wait_for_selector("#cnuHall")
    assert page.input_value("#cnuHall") == "E9"
    page.click("[data-km-date='2026-12-30']")
    assert page.is_disabled("#cnuPick") and not page.inner_text("#cnuPicked")
    page.click("#foodHubTabFree")
    page.click("#cnuReview summary")
    assert page.locator("#cnuNotices article").count() == 8
    page.click("#cnuMore")
    assert page.locator("#cnuNotices article").count() == 10
    page.select_option("#cnuGroup", "past")
    assert page.locator("#cnuNotices article").count() == 1
    page.click("#cnuNotices button[aria-pressed]")
    page.click("#langToggle")
    assert "Review required" in page.inner_text("#cnuNotices")
    assert page.get_attribute(".km-day[aria-pressed=true]", "data-km-date") == "2026-12-30"
    page.reload()
    page.click("#foodHubTabFree")
    page.click("#cnuReview summary")
    page.select_option("#cnuGroup", "all")
    page.check("#cnuOnly")
    assert page.locator("#cnuNotices article").count() == 1
    assert "building=N1" in page.get_attribute("#cnuNotices a:last-child", "href")
    page.fill("#cnuSearch", "missing")
    assert page.locator("#cnuNotices article").count() == 0
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors
    page.close()


@pytest.mark.parametrize("school, title, code, prefix", [
    ("hanbat", "한밭대", "S2", "hb"),
    ("hannam", "한남대", "B1", "hn"),
])
def test_student_union_navigation_and_isolation(browser, school, title, code, prefix):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.set_default_timeout(6000)
    page.clock.set_fixed_time("2026-12-29T12:00:00+09:00")
    errors, feeds = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != 'campus.invalid' or url.path.startswith(('/api/', '/data/kaist-menu/', '/data/campus/')):
            if url.hostname == 'campus.invalid':
                feeds.append(url.path)
            return route.abort()
        file = (ROOT / (url.path.lstrip('/') or 'index.html')).resolve()
        if ROOT in file.parents and file.is_file():
            return route.fulfill(path=str(file))
        return route.abort()

    page.route('**/*', serve)
    page.goto(BASE)
    page.click(f'#schoolPicker a[href="/?school={school}"]')
    page.wait_for_selector('#homeTitle')
    page.goto(BASE)
    assert title in page.inner_text('#homeTitle')
    page.click('[data-date="2026-12-30"]')
    dining = page.locator('.hc-campus-links a').first
    assert f'school={school}' in dining.get_attribute('href')
    if school == 'hanbat':
        dining.click()
        page.wait_for_selector('[data-km-date="2026-12-30"][aria-pressed=true]')
        page.goto(BASE)
    page.click('#homeMapOpen')
    library = 'S1' if school == 'hanbat' else '10'
    page.select_option('.home-map-note select', library)
    page.click(f'.home-map-pin[data-codes="{library}"]')
    assert '도서관' in page.inner_text('#homeMapCard')
    assert school in page.get_attribute('#homeMapCard a', 'href')
    page.select_option('.home-map-note select', code)
    page.click(f'.home-map-pin[data-codes="{code}"]')
    page.click('#homeMapCard a')
    page.wait_for_selector(f'#{prefix}Draw')
    assert f'school={school}' in page.url
    assert not page.evaluate('!!window.BabdodukAccount || !!window.BabdodukPush')
    page.click(f'#{prefix}Draw')
    if school == 'hanbat':
        assert '소고기미역국' in page.inner_text('.km-card')
        assert '원' in page.inner_text('#hbResult')
    else:
        assert page.locator('#hannamDining li').count() == 14
        assert page.locator('#hannamDining a').first.get_attribute('href') == 'https://my.hnu.kr/'
        first = page.inner_text('#hnResult')
        page.click('#hnDraw')
        assert first and first != page.inner_text('#hnResult')
        page.click('#langToggle')
        assert 'Mensa Christi' in page.inner_text('body')
        assert page.inner_text('#hnResult').isascii()
    page.click('#foodHubTabFree')
    assert page.is_visible(f'#{school}FreeExtras')
    if school == 'hannam':
        assert 'Mensa Christi' in page.inner_text('.gg-empty-menu')
    assert not page.is_visible('#cnuFreeExtras')
    page.click('.gg-choose-link')
    page.wait_for_selector('#pickApp')
    assert f'school={school}' in page.url
    assert not errors and not feeds
    page.close()


@pytest.mark.parametrize("school,title,points,code,halls", [
    ("snu", "서울대", 30, "63", 6),
    ("yonsei", "연세대", 21, "207", 1),
    ("korea", "고려대", 27, "A1", 2),
    ("skku", "성균관대", 15, "1", 3),
    ("sogang", "서강대", 27, "BW", 1),
    ("hanyang", "한양대", 36, "105", 4),
])
def test_seoul_school_routes(browser, school, title, points, code, halls):
    page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    page.set_default_timeout(4000)
    errors, unexpected = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != "campus.invalid":
            return route.abort()
        if url.path.startswith(("/api/", "/data/kaist-menu/", "/data/ggongbab/", "/data/campus/")):
            unexpected.append(url.path)
            return route.abort()
        path = (ROOT / (url.path.lstrip("/") or "index.html")).resolve()
        if ROOT in path.parents and path.is_file():
            return route.fulfill(path=str(path))
        return route.abort()

    page.route("**/*", serve)
    page.clock.set_fixed_time("2026-12-30T12:00:00+09:00")
    page.goto(BASE + "?school=choose")
    assert page.locator("#schoolPicker a").count() == 10
    page.focus(f'#schoolPicker a[href="/?school={school}"]')
    page.keyboard.press("Enter")
    page.wait_for_selector(f".school-{school} #homeTitle")
    page.goto(BASE)
    assert title in page.inner_text("#homeTitle")
    assert "충남" not in page.inner_text("body")
    menu = page.locator(".hc-campus-links a").first.get_attribute("href")
    assert f"school={school}" in menu and menu.endswith("#menu")
    assert ("date=2026-12-30" in menu) == (school != "yonsei")
    page.click("#homeMapOpen")
    page.wait_for_selector(".home-map-note select")
    assert page.locator(".home-map-note option").count() == points + 1
    page.select_option(".home-map-note select", code)
    page.click(f'.home-map-pin[data-codes="{code}"]')
    page.click("#homeMapCard a")
    page.wait_for_selector("#campusHallLinks a")
    assert f"school={school}&building={code}#menu" in page.url
    assert page.locator("#campusHallLinks a").count() == halls
    assert page.get_attribute("#cnuSource", "href").startswith("https://")
    if school == "yonsei":
        page.click("#yonseiDining button")
        assert page.inner_text("#yonseiDining output")
        assert not page.is_visible("#cnuPick")
    else:
        assert page.input_value("#cnuHall") == code
        page.click("#cnuPick")
        assert page.inner_text("#cnuPicked")
        page.click(f'[data-km-fav="{school}-{code}"]')
        assert page.evaluate("key => localStorage.getItem(key)", "babdoduk-menu-favorites-" + school)
    page.click("#langToggle")
    page.click("#foodHubTabFree")
    assert page.is_visible("#seoulFreeExtras")
    assert page.get_attribute("#seoulFreeExtras a", "href") == page.evaluate("window.babdodukNotices")
    assert "CNU" not in page.inner_text("body")
    page.click(".gg-choose-link")
    page.wait_for_selector("#pickApp")
    page.click("#schoolTools summary")
    page.click("#dishDraw")
    page.wait_for_selector("#dishDraw:enabled")
    assert page.inner_text("#dishResult") and "Could not" not in page.inner_text("#dishResult")
    page.fill("#schoolSplit input[name=total]", "10001")
    page.click("#schoolSplit button")
    assert page.inner_text("#schoolSplit output") == "₩5,001 + ₩5,000"
    assert not unexpected and not errors
    page.close()


def test_campus_plans_and_saved_items(browser):
    page = browser.new_page(viewport={"width": 360, "height": 800}, reduced_motion="reduce")
    page.set_default_timeout(6000)
    page.clock.set_fixed_time("2026-12-30T12:00:00+09:00")
    errors, unexpected = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def serve(route):
        url = urlsplit(route.request.url)
        if (url.path.startswith(("/data/kaist-menu/", "/data/ggongbab/", "/api/"))
                or "supabase" in route.request.url):
            unexpected.append(url.path)
            return route.abort()
        if url.hostname != 'campus.invalid':
            return route.abort()
        f = (ROOT / (url.path.lstrip("/") or "index.html")).resolve()
        if ROOT in f.parents and f.is_file():
            return route.fulfill(path=str(f))
        return route.abort()

    page.route("**/*", serve)
    page.goto(BASE + "?school=snu")
    page.click("#homeMapOpen")
    page.select_option(".home-map-note select", "62")
    page.click('.home-map-pin[data-codes="62"]')
    page.click("#homeMapCard .campus-link")
    page.click(".home-map-dialog-close")
    page.click('.hc-campus-links a[href^="tip.html"]')
    assert page.input_value("#campus-when") == '2026-12-30'
    page.fill('#campus-meal', '<img src=x> 간식')
    page.fill('#campus-place', '도서관, 1층')
    page.click('.campus-form button')
    page.wait_for_url('**/tip.html?school=snu&edit=*')
    page.fill('#campus-when', '2026-12-29')
    page.click('.campus-form button')
    assert len(page.evaluate("window.babdodukCampus.notes()")) == 1
    page.click('#navCampusMy')
    assert '<img src=x> 간식' in page.inner_text('#myApp')
    assert not page.locator('#myApp img').count()
    assert page.locator('#myApp a[href$="building=62"]').count() == 1
    with page.expect_download() as download:
        page.click('#myApp .campus-action')
    cal = download.value.path().read_text()
    assert 'DTSTART:20261229T030000Z' in cal and r'LOCATION:도서관\, 1층' in cal
    page.click('.site-footer a[href="ggongbab.html?school=snu#past"]')
    page.wait_for_selector('.campus-plans details[open] li')
    assert '도서관' in page.inner_text('.campus-plans details')
    page.click('#foodHubTabMenu')
    page.click('[data-km-fav="snu-63"]')
    page.goto(BASE + 'choose.html?school=snu')
    assert page.evaluate("""() => {
        const student = {id:'snu-63',building:'63',lunch:{items:['두부']}};
        const other = {...student,id:'cnu-E9',building:'E9'};
        const meals = BabdodukPick.servingMeals({restaurants:[student,other]}, 700);
        return meals.length === 1 && meals[0].resto.id === student.id;
    }""")
    page.goto(BASE + 'my.html?school=snu')
    assert page.locator('#myApp a[href$="building=63#menu"]').count() == 1
    page.goto(BASE + 'my.html?school=skku')
    assert not page.locator('#myApp .campus-list li').count()
    page.goto(BASE + 'my.html?school=snu')
    page.click('#langToggle')
    assert 'Central Library' in page.inner_text('#myApp')
    page.locator('#myApp .campus-remove').first.click()
    page.get_by_role('button', name='Confirm deletion').click()
    assert not page.evaluate("window.babdodukCampus.notes()")
    assert not errors and not unexpected
    page.close()


@pytest.mark.parametrize("school", "cnu hanbat hannam snu yonsei korea skku sogang hanyang".split())
def test_shared_school_directory(browser, school):
    page = browser.new_page()
    page.clock.set_fixed_time("2026-12-30T12:00:00+09:00")

    def serve(route):
        url = urlsplit(route.request.url)
        path = (ROOT / url.path.lstrip("/")).resolve()
        if url.hostname == "campus.invalid" and ROOT in path.parents and path.is_file():
            return route.fulfill(path=str(path))
        return route.abort()

    page.route("**/*", serve)
    page.goto(BASE + f"my.html?school={school}")
    assert page.is_visible('#myApp .my-card')
    for target in ['index', 'tip', 'my', 'ggongbab', 'mukbang', 'event', 'choose', 'history', 'privacy']:
        assert page.locator(f'a[href="{target}.html?school={school}"]').count(), target
    page.goto(BASE + f"tip.html?school={school}")
    assert page.is_visible('.campus-form') and not page.locator('#tipForm').count()
    assert not page.evaluate('window.BabdodukAccount || window.BabdodukPush || window.supabase')
    page.close()
