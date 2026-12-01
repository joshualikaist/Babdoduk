"""Shared site chrome: one source in shared/, a static copy in every page, and drift fails."""
import json
import re
import shutil
import subprocess
import sys

import sync_site_chrome as chrome
from check_site_ui import ROOT


def test_every_page_carries_the_shared_nav_and_footer():
    result = subprocess.run([sys.executable, str(ROOT / "scripts/sync_site_chrome.py"), "--check"],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout[-3000:]


def copy_stamped_files(tmp_path):
    """What the sync reads besides the pages: the scripts and stylesheets it stamps."""
    for folder in ("js", "css"):
        shutil.copytree(ROOT / folder, tmp_path / folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("vendor"))


def test_a_drifted_page_fails_the_check(tmp_path, monkeypatch, capsys):
    shutil.copytree(ROOT / "shared", tmp_path / "shared")
    shutil.copytree(ROOT / "i18n", tmp_path / "i18n")
    for page in list(chrome.PAGES) + list(chrome.LABEL_BLOCKS) + list(chrome.CONTENT_SCRIPTS) + ["data/content/labels.json"]:
        (tmp_path / page).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / page, tmp_path / page)
    copy_stamped_files(tmp_path)
    monkeypatch.setattr(chrome, "ROOT", tmp_path)
    monkeypatch.setattr(chrome, "SHARED", tmp_path / "shared")
    monkeypatch.setattr(chrome, "LABELS", tmp_path / "data/content/labels.json")
    monkeypatch.setattr(chrome, "I18N", tmp_path / "i18n")
    assert chrome.main(["--check"]) == 0
    # A translation is written once, in i18n/: an edit there reaches every page that shows it.
    english = json.loads((tmp_path / "i18n/en.json").read_text(encoding="utf-8"))
    english["footer.contact"] = "Get in touch"
    (tmp_path / "i18n/en.json").write_text(json.dumps(english, ensure_ascii=False), encoding="utf-8")
    assert chrome.main(["--check"]) == 1
    assert chrome.main([]) == 0 and chrome.main(["--check"]) == 0
    for page in chrome.PAGES:
        assert "'footer.contact': 'Get in touch'," in (tmp_path / page).read_text(encoding="utf-8"), page
    # A label is named in one place: an edit there fails the check until the pages are rewritten.
    labels = json.loads((tmp_path / "data/content/labels.json").read_text(encoding="utf-8"))
    labels["freeFood"]["lunchbox"]["en"] = "Packed lunch"
    labels["cuisines"]["byGroup"]["mexican"] = "멕시칸"
    (tmp_path / "data/content/labels.json").write_text(json.dumps(labels, ensure_ascii=False), encoding="utf-8")
    assert chrome.main(["--check"]) == 1
    assert chrome.main([]) == 0 and chrome.main(["--check"]) == 0
    assert "'gg.food.lunchbox': 'Packed lunch'," in (tmp_path / "ggongbab.html").read_text(encoding="utf-8")
    assert '"mexican": "멕시칸"' in (tmp_path / "js/eat-slot.js").read_text(encoding="utf-8")
    capsys.readouterr()
    page = tmp_path / "event.html"
    drifted = page.read_text(encoding="utf-8").replace('href="event.html" class="footer-a"',
                                                        'href="tip.html" class="footer-a"')
    assert drifted != page.read_text(encoding="utf-8")
    page.write_text(drifted, encoding="utf-8")
    assert chrome.main(["--check"]) == 1
    assert "event.html" in capsys.readouterr().out
    assert chrome.main([]) == 0 and chrome.main(["--check"]) == 0  # rewriting restores the shared copy


def test_a_changed_file_gets_a_new_address(tmp_path, monkeypatch, capsys):
    """The stamps follow the files, through the module imports; a stale one fails --check."""
    shutil.copytree(ROOT / "shared", tmp_path / "shared")
    shutil.copytree(ROOT / "i18n", tmp_path / "i18n")
    for page in list(chrome.PAGES) + list(chrome.LABEL_BLOCKS) + list(chrome.CONTENT_SCRIPTS) + ["data/content/labels.json"]:
        (tmp_path / page).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / page, tmp_path / page)
    copy_stamped_files(tmp_path)
    for name, value in (("ROOT", tmp_path), ("SHARED", tmp_path / "shared"), ("I18N", tmp_path / "i18n"),
                        ("LABELS", tmp_path / "data/content/labels.json")):
        monkeypatch.setattr(chrome, name, value)
    assert chrome.main(["--check"]) == 0

    def stamp_of(path):
        return chrome.stamp((tmp_path / path).read_bytes())

    def read(path):
        return (tmp_path / path).read_text(encoding="utf-8")

    # A stylesheet: every page that links it moves to the new address.
    old = stamp_of("css/site.css")
    with open(tmp_path / "css/site.css", "a", encoding="utf-8") as css:
        css.write("\n/* changed */\n")
    assert chrome.main(["--check"]) == 1 and "site chrome drift" in capsys.readouterr().out
    assert chrome.main([]) == 0 and chrome.main(["--check"]) == 0
    new = stamp_of("css/site.css")
    assert new != old
    for page in chrome.PAGES:
        assert f'href="css/site.css?v={new}"' in read(page) and f"css/site.css?v={old}" not in read(page), page
    # A module two imports deep: its importer, that one's importer and the home page all move.
    before = {path: stamp_of(path) for path in ("js/campus-map.js", "js/home-map.js")}
    with open(tmp_path / "js/campus-place.js", "a", encoding="utf-8") as js:
        js.write("\n// changed\n")
    assert chrome.main(["--check"]) == 1
    assert chrome.main([]) == 0 and chrome.main(["--check"]) == 0
    assert f"'./campus-place.js?v={stamp_of('js/campus-place.js')}'" in read("js/campus-map.js")
    assert f"'./campus-map.js?v={stamp_of('js/campus-map.js')}'" in read("js/home-map.js")
    assert f'src="js/home-map.js?v={stamp_of("js/home-map.js")}"' in read("index.html")
    assert all(stamp_of(path) != stamp for path, stamp in before.items())
    # A page script loaded by name (event.html's world cup) carries its stamp too.
    assert f"'js/worldcup.js?v={stamp_of('js/worldcup.js')}'" in read("event.html")


def test_nav_and_footer_work_without_javascript_and_mark_one_current_page():
    for page, config in chrome.PAGES.items():
        html = (ROOT / page).read_text(encoding="utf-8")
        nav = html[html.index('<header class="site-nav"'):html.index("</header>")]
        footer = html[html.index('<footer class="site-footer"'):html.index("</footer>")]
        # 오늘 뭐 먹지 is a direct destination and the magazine sits in the More menu (owner 2026-11-04);
        # no Food Log in the chrome.
        assert 'href="choose.html"' in nav and 'href="mukbang.html"' in nav, page
        # The footer lists every public page in four groups (owner 2026-11-18: "너무 간추렸잖아.
        # 필요한거는 넣어야지"), including the top menu's direct ones; never a lab-only page.
        direct = re.findall(r'class="site-nav-direct[^"]*" href="([^"]+)"', nav)
        links = re.findall(r'<a href="([^"]+)"', footer)
        assert all(href in links for href in direct), page
        assert footer.count('class="footer-group"') == 4, page
        for lab_only in ("food.html", "lab.html", "lab-ggongbab.html", "cardnews.html", "bobyak.html"):
            assert f'href="{lab_only}' not in footer, (page, lab_only)
        assert nav.index('href="choose.html"') < nav.index('id="navMorePanel"') < nav.index('href="mukbang.html"'), page
        for gone in ("mukbang.html#what", 'href="food.html"'):
            assert gone not in nav and gone not in footer, (page, gone)
        current = re.findall(r'href="([^"]+)" aria-current="page"', nav)
        assert current == ([config["current"]] if config["current"] else []), (page, current)
        # Who runs it and where the listings come from (owner 2026-11-18).
        assert re.search(r'<p data-i18n="footer.unofficial">[^<]+</p>', footer), page
        assert re.search(r'<p data-i18n="footer.sources">[^<]+</p>', footer), page
    assert "<script" not in (ROOT / "shared/nav.html").read_text(encoding="utf-8")
    assert "<script" not in (ROOT / "shared/footer.html").read_text(encoding="utf-8")


def test_the_contact_label_is_a_chrome_string_in_both_languages():
    for page in chrome.PAGES:
        html = (ROOT / page).read_text(encoding="utf-8")
        footer = html[html.index('<footer class="site-footer"'):html.index("</footer>")]
        assert '<span data-i18n="footer.contact">문의</span>' in footer, page
        ko, en = html[html.index("ko: {"):html.index("en: {")], html[html.index("en: {"):]
        assert "'footer.contact': '문의'," in ko and "'footer.contact': 'Contact'," in en, page
        english = en[:en.index("\n      }")]
        assert "문의" not in english, page  # the English table never shows the Korean label


def test_every_pull_request_runs_the_tests_and_the_content_validator():
    import check_all
    workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
    assert "on:\n  pull_request:\n  push:" in workflow
    assert "run: python scripts/check_all.py --ci --part ${{ matrix.part }}\n" in workflow
    assert "part: [suite, site-ui]" in workflow and "fail-fast: false" in workflow
    assert "name: ${{ matrix.part == 'suite' && 'test-suite' || 'site-ui' }}" in workflow
    aggregate = workflow[workflow.index("  tests:\n"):]
    assert "if: always()" in aggregate and "needs: checks" in aggregate
    assert "CHECKS_RESULT: ${{ needs.checks.result }}" in aggregate
    assert 'run: test "$CHECKS_RESULT" = success' in aggregate
    assert "continue-on-error" not in workflow
    gates = dict(check_all.stages(quick=False, ci=True))
    assert set(gates) == {"chrome sync", "content", "tests", "site UI"}
    assert gates["content"][1:] == ["scripts/validate_content.py"]
    assert gates["chrome sync"][1:] == ["scripts/sync_site_chrome.py", "--check"]
    assert gates["tests"][:4] == [sys.executable, "-m", "pytest", "tests"]
    # The full matrix is scheduled separately, never silently excluded from CI coverage.
    assert gates["tests"][-2:] == ["--deselect", check_all.SITE_UI_TEST]
    assert gates["site UI"][:4] == [sys.executable, "-m", "pytest", check_all.SITE_UI_TEST]
    assert (check_all.stages(quick=False, ci=True, part="suite") +
            check_all.stages(quick=False, ci=True, part="site-ui")) == list(gates.items())
    assert all("-k" not in cmd and "--ignore" not in cmd for cmd in gates.values())
    assert "cache-dependency-path: |\n            requirements-dev.txt\n            requirements-ggongbab.txt" in workflow
    assert "paths-ignore:\n      - 'data/**'\n      - 'research/**'" in workflow
    assert "permissions:\n  contents: read" in workflow and "secrets." not in workflow and "schedule:" not in workflow
    # Only the screenshot comparison is left to ui-guardian, by name; nothing else is skipped.
    assert "BABDODUK_CHROME_VISUAL: skip" in workflow and "--deselect" not in workflow and " -k " not in workflow
    for forbidden in ("--update-chrome-baselines", "--adopt-chrome-baselines", "--approval", "git push", "vercel"):
        assert forbidden not in workflow, forbidden


def test_ci_runs_the_structural_and_the_visual_guardian_and_never_rebaselines():
    workflow = (ROOT / ".github/workflows/ui-guardian.yml").read_text(encoding="utf-8")
    assert not (ROOT / ".github/workflows/site-chrome.yml").exists()
    assert "python scripts/sync_site_chrome.py --check" in workflow
    assert "python3 scripts/check_site_ui.py --chrome-only" in workflow
    assert "BABDODUK_BROWSER: chromium" in workflow
    assert re.search(r"image: mcr\.microsoft\.com/playwright/python:v[\d.]+-noble-amd64@sha256:[0-9a-f]{64}", workflow)
    assert "if: failure()" in workflow and "path: .local/visual-diff/" in workflow
    for path in ("'**.html'", "'css/**'", "'js/**'", "'shared/**'", "'scripts/check_site_ui.py'",
                 "'scripts/sync_site_chrome.py'", "'tests/visual/chrome/**'", "'.github/workflows/ui-guardian.yml'"):
        assert workflow.count(path) == 2, path  # push and pull_request
    assert "data/" not in workflow  # generated-data bot pushes do not run the browser job
    assert "permissions:\n  contents: read" in workflow and "secrets." not in workflow and "schedule:" not in workflow
    for forbidden in ("--update-chrome-baselines", "--adopt-chrome-baselines", "--approval"):
        assert forbidden not in workflow, forbidden


def test_baseline_changes_refuse_to_run_in_ci(monkeypatch):
    import check_site_ui
    monkeypatch.setattr(check_site_ui, "IN_CI", True)
    for action in (lambda: check_site_ui.update_chrome_baselines("approved"),
                   lambda: check_site_ui.adopt_chrome_baselines(ROOT, "linux-chromium", "approved")):
        try:
            action()
        except SystemExit as exc:
            assert "refusing" in str(exc)
        else:
            raise AssertionError("baseline change ran in CI")


def test_every_platform_set_is_complete_and_owner_approved():
    import check_site_ui
    names = set(check_site_ui.expected_shots())
    sets = sorted(p for p in (ROOT / "tests/visual/chrome").iterdir() if p.is_dir())
    assert [p.name for p in sets] == ["linux-chromium", "windows-chrome"]
    for folder in sets:
        assert {p.name for p in folder.glob("*.png")} == names, folder.name
        manifest = json.loads((folder / "BASELINES.json").read_text(encoding="utf-8"))
        assert manifest["platform"] == folder.name and "PENDING" not in manifest["approval"]
        assert manifest["approval"].startswith("Owner approved"), manifest["approval"]


def test_a_guardian_failure_still_runs_the_visual_comparison_and_names_the_page(tmp_path, monkeypatch):
    import check_site_ui as ui

    class Page:
        def screenshot(self, **_):
            return b"capture"

    class Browser:
        def close(self):
            pass

    class Playwright:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def guardian(page):
        detail = ("event.html ko 1440x900", "the footer sits on the page canvas on every page", {"background-color": "x"})
        raise AssertionError(f"site guardian: {detail}", detail)

    ran = []
    monkeypatch.setattr(ui, "DIFF_DIR", tmp_path / "visual-diff")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(ui, "sync_playwright", Playwright)
    monkeypatch.setattr(ui, "launch", lambda pw: Browser())
    monkeypatch.setattr(ui, "new_context", lambda browser: type("Context", (), {"new_page": lambda self: Page()})())
    monkeypatch.setattr(ui, "site_guardian", guardian)
    monkeypatch.setattr(ui, "chrome_visual", lambda page: ran.append("visual") or 84)
    try:
        ui.run_chrome_checks()
    except AssertionError as exc:
        assert "site guardian" in str(exc)
    else:
        raise AssertionError("a guardian failure passed the gate")
    assert ran == ["visual"]
    summary = (tmp_path / "visual-diff/SUMMARY.md").read_text(encoding="utf-8")
    assert "| guardian-event-ko-1440px.png | event.html | ko | 1440px | the footer sits on the page canvas on every page |" in summary
    assert (tmp_path / "visual-diff/guardian-event-ko-1440px.png").read_bytes() == b"capture"


def test_a_tree_without_the_lab_only_feed_still_syncs(tmp_path, monkeypatch):
    """main has no js/ggongbab-public-feed.js (the public feed is lab-only): the sync leaves its block
    out there, and any other missing script still stops it."""
    for folder in ("shared", "i18n"):
        if (ROOT / folder).exists():
            shutil.copytree(ROOT / folder, tmp_path / folder)
    for page in list(chrome.PAGES) + ["js/eat-slot.js", *chrome.CONTENT_SCRIPTS, "data/content/labels.json"]:
        (tmp_path / page).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / page, tmp_path / page)
    copy_stamped_files(tmp_path)
    (tmp_path / "js/ggongbab-public-feed.js").unlink(missing_ok=True)        # as on main
    for name, value in (("ROOT", tmp_path), ("SHARED", tmp_path / "shared"), ("I18N", tmp_path / "i18n"),
                        ("LABELS", tmp_path / "data/content/labels.json")):
        if hasattr(chrome, name):
            monkeypatch.setattr(chrome, name, value)
    monkeypatch.setattr(chrome, "LABEL_BLOCKS", chrome.present(chrome.ALL_LABEL_BLOCKS, tmp_path))
    assert list(chrome.LABEL_BLOCKS) == ["js/eat-slot.js"]
    assert chrome.main(["--check"]) == 0
    (tmp_path / "js/eat-slot.js").unlink()
    try:
        chrome.main(["--check"])
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("a missing script passed the sync")
