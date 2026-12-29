"""Offline deployment and food-source boundaries."""
import base64
import hashlib
import re
import subprocess
from pathlib import Path

import pytest
from deploy_headers import response_headers
from stage_cnu_meals import meals, MEALS

ROOT = Path(__file__).resolve().parents[1]


def test_exact_script_allowlist():
    csp = response_headers("/")["Content-Security-Policy"]
    assert "script-src-attr 'none'" in csp
    sources = csp.split("script-src ")[1].split(";")[0].split()
    assert "'unsafe-inline'" not in sources
    expected = set()
    for page in ROOT.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r"<[^>]+\son\w+\s*=", html, re.I)
        for attrs, text in re.findall(r"<script\b([^>]*)>(.*?)</script>", html, re.S):
            if "src=" not in attrs:
                digest = hashlib.sha256(text.encode()).digest()
                expected.add("'sha256-" + base64.b64encode(digest).decode() + "'")
    assert expected == {s for s in sources if s.startswith("'sha256-")}


def test_workflows_use_immutable_actions():
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        for name in re.findall(r"uses:\s+(actions/\S+)", path.read_text(encoding="utf-8")):
            assert re.fullmatch(r"actions/[\w-]+@[a-f0-9]{40}", name), path


def test_meals_projection():
    row = dict(name="제2학생회관", meal="중식", audience="학생", label="정식", items=["두부"], extra="omit")
    day = dict(date="2026-12-29", url=MEALS+"2026.12.29", rows=[row])
    week = dict(school="cnu", fetchedAt="2026-12-29T10:00:00+09:00", days=[day], hallImage="omit")
    assert "omit" not in str(meals(week))
    for value in ("https://invalid.example", "010-0000-0000", "<img>", "a@example.invalid"):
        row["items"] = [value]
        with pytest.raises(ValueError):
            meals(week)


def test_lab_menu_function():
    subprocess.run(["node", "tests/cnu_menu.cjs"], cwd=ROOT, check=True)


def test_hanbat_weekly_menu():
    subprocess.run(["node", "tests/hanbat_menu.cjs"], cwd=ROOT, check=True)
