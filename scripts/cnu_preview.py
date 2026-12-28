"""Render the CNU collector's last complete generation on loopback only.

The review data never enters a tracked page, public JSON or a static site directory.
"""
import argparse
import base64
from datetime import date, datetime, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import threading
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PROTOTYPE = ROOT.parent.parent / "chungnam-prototype"
BOARD = "https://plus.cnu.ac.kr/_prog/_board/?code=sub07_0701&site_dvs_cd=kr&menu_dvs_cd=0701&mode=V&no="
HUSS = "https://huss.cnu.ac.kr/bbs/board.php?bo_table=notice&wr_id="
MEALS = "https://mobileadmin.cnu.ac.kr/food/index.jsp?searchYmd="
MARKER = "<!-- cnu-local-snapshot -->"


def require(ok):
    if not ok:
        raise ValueError("Invalid CNU review generation")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot(folder):
    # Resolve 'current' once, even when the collector is switching generations.
    folder = folder.resolve(strict=True)
    week = read(folder / "cnu-week.json")
    rows = read(folder / "cnu-review.json")
    sources = read(folder / "sources.json")
    require(week["school"] == "cnu" and 1 <= len(week["days"]) <= 7)
    checked = datetime.fromisoformat(week["checkedAt"])
    require(checked.utcoffset() == timedelta(hours=9))
    days = []
    for day in week["days"]:
        iso = date.fromisoformat(day["date"]).isoformat()
        require(day["url"] == MEALS + iso.replace("-", "."))
        require(not days or iso > days[-1]["date"])
        menus = []
        for menu in day["rows"]:
            require(menu["audience"] in ("학생", "직원") and menu["meal"] in ("조식", "중식", "석식"))
            require(isinstance(menu["items"], list) and menu["items"])
            require(all(isinstance(value, str) for value in [menu["name"], menu["label"], *menu["items"]]))
            menus.append({k: menu[k] for k in ("name", "meal", "audience", "label", "items")})
        days.append(dict(date=iso, rows=menus))
    require(any(day["rows"] for day in days))
    image = week.get("hallImage", "")
    if image:
        require(image.startswith("data:image/png;base64,") and len(image) < 4000000)
        require(base64.b64decode(image.split(",")[1], validate=True).startswith(b"\x89PNG\r\n\x1a\n"))
    notices = []
    seen = set()
    for row in rows:
        no = row["notice_no"]
        require(re.fullmatch(r"(?:huss-)?[0-9]+", no) and no not in seen)
        seen.add(no)
        url = HUSS + no[5:] if no.startswith("huss-") else BOARD + no
        require(row["school"] == "충남대학교" and row["source_url"] == url and row["needs_review"] is True)
        require(row["status"] in ("free", "paid", "unclear", "not_food"))
        require(row["quote_field"] in ("body", "title") and row["quote"].strip())
        require(row["quote"] in sources[no][row["quote_field"]] and row["title"] == sources[no]["title"])
        require(len(row["reasons"]) == 2 and all(isinstance(x, str) for x in row["reasons"]))
        if row["event_date"]:
            require(date.fromisoformat(row["event_date"]).isoformat() == row["event_date"])
        if row["status"] == "free":
            require(row["event_date"] and row["venue"] and row["campus"] and row["quote_field"] == "body")
        notices.append({k: row[k] for k in ("title", "status", "source_url", "event_date", "campus",
                                             "venue", "reasons", "notice_no", "posted")})
    require(seen == set(sources))
    return dict(checked=checked.strftime("%Y-%m-%d %H:%M KST"), days=days, notices=notices, image=image)


def render(folder, page="index.html"):
    require(page in ("index.html", "choose.html", "ggongbab.html"))
    html = (ROOT / page).read_text(encoding="utf-8")
    require(html.count(MARKER) == 1)
    bundle = snapshot(folder)
    bundle["hasImage"] = bool(bundle.pop("image"))
    if page != "ggongbab.html":
        del bundle["notices"]
    elif bundle["hasImage"]:
        html = html.replace('<img alt="" data-i18n-alt="cnu.hallImage"',
                            '<img src="/_cnu/hall" loading="lazy" alt="" data-i18n-alt="cnu.hallImage"')
    data = json.dumps(bundle, ensure_ascii=False).replace("<", r"\u003c")
    return html.replace(MARKER, '<script type="application/json" id="cnuLocal">' + data + '</script>')


class Preview(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_head(self):
        path = unquote(urlsplit(self.path).path)
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        if path in ("/", "/index.html", "/choose.html", "/ggongbab.html", "/_cnu/hall"):
            try:
                mime = "text/html; charset=utf-8"
                if path == "/_cnu/hall":
                    image = snapshot(self.server.folder)["image"]
                    if not image:
                        return self.send_error(404)
                    content = base64.b64decode(image.split(",")[1], validate=True)
                    mime = "image/png"
                else:
                    page = path[1:] or "index.html"
                    school = parse_qs(urlsplit(self.path).query).get("school", [None])[0]
                    if school == "cnu" or (path == "/" and school is None):
                        content = render(self.server.folder, page).encode("utf-8")
                    else:
                        content = (ROOT / page).read_bytes()
            except (ValueError, KeyError, TypeError, OSError, AttributeError):
                return self.send_error(503, "CNU snapshot unavailable")
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'; connect-src 'self'")
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(content)
            return None
        file = Path(self.translate_path(self.path)).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():
            return self.send_error(404)
        rel = file.relative_to(ROOT)
        if any(p.startswith(".") for p in rel.parts) or not (
            rel.parts[0] in ("images", "css", "js", "data") or
            len(rel.parts) == 1 and (rel.suffix == ".html" or rel.name == "manifest.json")
        ):
            return self.send_error(404)
        return super().send_head()


def refresh(prototype):
    subprocess.run(["python3", "-B", "refresh.py"], cwd=prototype, timeout=930, check=True)
    snapshot(prototype / "current")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prototype", type=Path, default=PROTOTYPE)
    parser.add_argument("--port", type=int, default=8129)
    parser.add_argument("--refresh", action="store_true", help="Refresh official CNU sources before serving")
    parser.add_argument("--repeat-hours", type=int, choices=range(1, 25))
    args = parser.parse_args()
    if args.refresh:
        refresh(args.prototype)
    folder = args.prototype / "current"
    data = snapshot(folder)
    print(data["checked"], len(data["days"]), "days,", len(data["notices"]), "under review")
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(Preview, directory=str(ROOT))) as server:
        server.folder = folder
        stop = threading.Event()

        def repeat():
            while not stop.wait(args.repeat_hours * 3600):
                try:
                    refresh(args.prototype)
                except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError) as exc:
                    print("CNU refresh failed:", type(exc).__name__, flush=True)

        if args.repeat_hours:
            threading.Thread(target=repeat, daemon=True).start()
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()


if __name__ == "__main__":
    main()
