"""The lab monthly recap uses account RPCs with explicitly selected past events."""
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EVENT = "11111111-1111-1111-1111-111111111111"
GROUP = "22222222-2222-2222-2222-222222222222"


def test_monthly_recap_and_group_invite():
    requests = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.clock.set_fixed_time("2026-12-12T15:30:00+09:00")
        page.add_init_script("localStorage.setItem('babdoduk-lang', 'en')")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def route(request):
            url = urlparse(request.request.url)
            if url.hostname != "babdoduk-lab.vercel.app":
                return request.abort()
            path = ROOT / url.path.lstrip("/")
            if path.name == "babdoduk-account.js":
                return request.fulfill(content_type="text/javascript", body="""
                    window.BabdodukAccount = {
                      hasSession: () => true, currentUser: async () => ({id: 'me'}),
                      client: async () => ({ rpc(name, params) {
                        return { abortSignal: async () => {
                          const response = await fetch('/test-rpc', {method:'POST', body:JSON.stringify({name, params})});
                          return await response.json();
                        }};
                      } })
                    };
                """)
            if url.path == "/test-rpc":
                payload = json.loads(request.request.post_data)
                assert payload["name"] == "monthly_meals"
                params = payload["params"]
                requests.append(params)
                group = GROUP if any(item["p_action"] == "join" for item in requests) else None
                writes = [item for item in requests if item["p_action"] in {"record", "undo"}]
                rows = [{"event": EVENT, "day": "2026-12-11", "won": 8000}] if writes and writes[-1]["p_action"] == "record" else []
                leaders = [{"rank": 1, "nickname": "Friend", "meals": 2}, {"rank": 2, "nickname": "Student", "meals": len(rows), "own": True}]
                return request.fulfill(json={"data": {"group": group, "records": rows, "leaders": leaders if group else []}})
            if url.path in {"/data/ggongbab/archive/index.json", "/data/ggongbab/latest.json"}:
                return request.fulfill(json={"events": [
                    {"id": EVENT, "title": "Pizza Night", "startAt": "2026-12-11T18:00:00+09:00", "food": {"provided": "true"}},
                    {"id": GROUP, "title": "Future Event", "startAt": "2026-12-13T18:00:00+09:00", "food": {"provided": "true"}},
                ]})
            if path.is_file() and ROOT in path.resolve().parents:
                return request.fulfill(path=str(path))
            return request.fulfill(status=404)

        page.route("**/*", route)
        page.goto(f"https://babdoduk-lab.vercel.app/monthly.html#monthly-meals={GROUP}",
                  wait_until="networkidle")
        assert page.locator("#monthly-event option").count() == 2
        page.locator("#monthly-nickname").fill("Student")
        page.get_by_role("button", name="Join the group you were invited to").click()
        page.get_by_text("Rank 1 · Friend · 2 visits").wait_for()
        assert requests[-1] == {"p_month": "2026-12-01", "p_action": "join", "p_nickname": "Student", "p_group": GROUP}
        page.locator("#monthly-event").select_option(EVENT)
        page.get_by_role("button", name="I ate this").click()
        page.get_by_text("Estimated savings of ₩8,000", exact=False).wait_for()
        assert page.locator("#monthly-event option").count() == 1
        assert page.locator("#monthly-invite").input_value().endswith(GROUP)
        page.get_by_role("button", name="Remove record").click()
        page.get_by_text("Savings appear when a logged visit", exact=False).wait_for()
        page.locator("#langToggle").click()
        page.get_by_role("heading", name="이달의 꽁밥왕").wait_for()
        assert page.locator("#monthly-summary").inner_text().startswith("꽁밥 0회")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        browser.close()
