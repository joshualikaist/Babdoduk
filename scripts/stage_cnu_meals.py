"""Prepare the existing lab menu client from a reviewed, local CNU menu week.

No network, publication, announcements, images, or free-form metadata. Review
the diff and run sync_site_chrome.py before a normal lab integration.
"""
from datetime import date, datetime, timedelta
import json
import re

from cnu_preview import MEALS, PROTOTYPE, ROOT, read, require

HALLS = {"제1학생회관", "제2학생회관", "제3학생회관", "제4학생회관", "생활과학대학"}
MARKER = "  var labWeek = "


def meals(week):
    require(week["school"] == "cnu" and 1 <= len(week["days"]) <= 7)
    checked = datetime.fromisoformat(week["fetchedAt"])
    require(checked.utcoffset() == timedelta(hours=9))
    days = []
    for day in week["days"]:
        stamp = date.fromisoformat(day["date"])
        require(stamp.isoformat() == day["date"] and stamp.isocalendar()[:2] == checked.date().isocalendar()[:2])
        require(not days or day["date"] > days[-1]["date"])
        require(day["url"] == MEALS + stamp.strftime("%Y.%m.%d"))
        rows = []
        require(len(day["rows"]) <= 80)
        for row in day["rows"]:
            require(row["name"] in HALLS and row["audience"] in ("학생", "직원"))
            require(row["meal"] in ("조식", "중식", "석식"))
            require(isinstance(row["items"], list) and 1 <= len(row["items"]) <= 30)
            for text in [row["label"], *row["items"]]:
                require(isinstance(text, str) and re.fullmatch(r"[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 &(),./+%·~*원-]{0,100}", text))
                require(not re.search(r"(?:\d[ -]?){8}|https?|www\.", text, re.I))
            require(all(item.strip() for item in row["items"]))
            rows.append({k: row[k] for k in ("name", "meal", "audience", "label", "items")})
        days.append(dict(date=day["date"], rows=rows))
    require(any(day["rows"] for day in days))
    return dict(checked=checked.strftime("%Y-%m-%d %H:%M KST"), days=days)


def main():
    bundle = meals(read((PROTOTYPE / "current").resolve(strict=True) / "cnu-week.json"))
    script = ROOT / "js/kaist-menu.js"
    text = script.read_text(encoding="utf-8")
    start = text.index(MARKER) + len(MARKER)
    end = text.index(";\n", start)
    value = json.dumps(bundle, ensure_ascii=False, indent=2).replace("\n", "\n  ")
    script.write_text(text[:start] + value + text[end:], encoding="utf-8")
    print(bundle["checked"], sum(len(d["rows"]) for d in bundle["days"]), "menus. Review js/kaist-menu.js.")


if __name__ == "__main__":
    main()
