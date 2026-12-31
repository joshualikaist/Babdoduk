# -*- coding: utf-8 -*-
"""Session refresh (owner request 2026-11-30, docs/SESSION_REFRESH.md).

The Portal's session ended about 4 h 26 min after every login (2026-11-18..30), and the owner cannot approve a
new login while asleep (03:00-10:00). The owner's own remedy is to press the refresh button now and then. Every
two hours this does what a person would, in the Ops Chrome, on tabs that are already logged in:
  1. a reload of the Portal tab as it is (`Page.reload`, the browser's own refresh button or F5). The first
     version pressed the to-do widget's `fn_refresh()` instead; on 2026-11-30 the session still ended 4 h 26 min
     after login, and the owner pointed out that the refresh they meant is the browser's (2026-12-01);
  2. a reload of the Dooray mail tab as it is (`Page.reload`, no address of its own).
Whether this lengthens the session is measured, not assumed: the state file keeps the minutes since the last
login for every press, and docs/SESSION_REFRESH.md says how to read it.

It never types, never navigates anywhere, never opens a tab, never touches a login or verification page, never
reads or stores a cookie, token or password, and never clicks anything. A tab that shows a
login page is left alone (the Easy Login assist and the owner handle that). Only fixed reason codes are logged.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

from .easy_login import LOCK, Page, page_kind
from .ops_storage import OpsError, SafeLog, atomic_json, dooray_tab_lock, read_json

STATE = "session-refresh-state.json"
LOG = "ops-session-refresh.log"
PORTAL_HOST = "portal.kaist.ac.kr"
MIN_GAP_SECONDS = 100 * 60      # the timer fires every two hours; a stray extra run within 100 minutes does nothing
DAILY_MAX = 14                  # twelve timer runs a day, a little room for manual ones
PORTAL_SETTLE_SECONDS = 10      # a reloaded Portal main page settles; wait before looking at the tab again
MAIL_SETTLE_SECONDS = 20        # a reloaded Dooray inbox settles about this long (docs/GGONGBAB_RESIDENT_OPS.md)

CODES = frozenset({
    "SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_PORTAL_NO_TAB",
    "SESSION_REFRESH_PORTAL_LOGGED_OUT", "SESSION_REFRESH_PORTAL_SESSION_ENDED",
    "SESSION_REFRESH_MAIL_RELOADED", "SESSION_REFRESH_MAIL_NO_TAB", "SESSION_REFRESH_MAIL_LOGGED_OUT",
    "SESSION_REFRESH_MAIL_SESSION_ENDED", "SESSION_REFRESH_MAIL_BUSY",
    "SESSION_REFRESH_TOO_SOON", "SESSION_REFRESH_BUSY", "SESSION_REFRESH_BROWSER_UNAVAILABLE",
    "SESSION_REFRESH_OPS_DISABLED",
})


def portal_tab(pages: list[dict]) -> tuple[str, Optional[dict]]:
    """('reload', tab) for a Portal page that is not a login page, ('out', None) when the Portal or its SSO shows a
    login page and there is no such tab, ('none', None) otherwise."""
    state = "none"
    for tab in pages:
        url = tab.get("url") or ""
        parts = urlsplit(url)
        if parts.scheme != "https":
            continue
        kind = page_kind(url)
        if (parts.hostname or "").lower() == PORTAL_HOST and kind == "":
            return "reload", tab
        if kind in ("portal_login", "sso_view", "sso_mfa"):
            state = "out"
    return state, None


def mail_tab(pages: list[dict], mail_host: str) -> tuple[str, Optional[dict]]:
    """('reload', tab) for the Dooray mail list, ('out', None) for Dooray's account-type login page."""
    state = "none"
    for tab in pages:
        kind = page_kind(tab.get("url") or "", mail_host)
        if kind == "dooray_mail":
            return "reload", tab
        if kind == "dooray_idp":
            state = "out"
    return state, None


def normalize(state: dict, now: float) -> dict:
    return {"runs": [float(t) for t in state.get("runs") or [] if now - float(t) < 86400],
            "last": state.get("last") if isinstance(state.get("last"), dict) else None}


def gate(state: dict, now: float) -> Optional[str]:
    """None when a refresh may run now, else the reason it may not (state already normalized)."""
    runs = state["runs"]
    if runs and now - max(runs) < MIN_GAP_SECONDS:
        return "SESSION_REFRESH_TOO_SOON"
    if len(runs) >= DAILY_MAX:
        return "SESSION_REFRESH_TOO_SOON"
    return None


def minutes_since_login(local: Path, now: float) -> Optional[int]:
    """Minutes since the workers last resumed after a login (ops-control.json), the measure of the session's age."""
    try:
        resumed = float((read_json(Path(local) / "ops-control.json", {}) or {}).get("resume"))
    except (TypeError, ValueError):
        return None
    return int((now - resumed) // 60) if 0 < resumed <= now else None


def refresh(local: Path, port: int, *, mail_host: str, targets, cdp, now=time.time, sleep=time.sleep) -> list[str]:
    """One refresh. Returns its reason codes; a run that did nothing is still one code, and counts toward the gap
    only when it reached a tab."""
    local = Path(local)
    control = read_json(local / "ops-control.json", {}) or {}
    if control.get("enabled") is False:
        return ["SESSION_REFRESH_OPS_DISABLED"]
    state = normalize(read_json(local / STATE, {}), now())
    blocked = gate(state, now())
    if blocked:
        return [blocked]
    try:
        pages = targets(port)
    except OpsError:
        return ["SESSION_REFRESH_BROWSER_UNAVAILABLE"]
    portal_state, portal = portal_tab(pages)
    mail_state, mail = mail_tab(pages, mail_host)
    codes: list[str] = []
    started = now()
    if portal is None:
        codes.append("SESSION_REFRESH_PORTAL_LOGGED_OUT" if portal_state == "out" else "SESSION_REFRESH_PORTAL_NO_TAB")
    if mail is None:
        codes.append("SESSION_REFRESH_MAIL_LOGGED_OUT" if mail_state == "out" else "SESSION_REFRESH_MAIL_NO_TAB")

    def count_run():
        state["runs"].append(started)       # reserve before touching the first tab
        atomic_json(local / STATE, state)

    def reload_mail(client):
        with dooray_tab_lock(local) as acquired:
            if not acquired:
                return "SESSION_REFRESH_MAIL_BUSY"
            # The Portal reload may have changed the mail tab since discovery.
            _, current = mail_tab(targets(port), mail_host)
            if current is None or current["id"] != mail["id"]:
                return "SESSION_REFRESH_MAIL_SESSION_ENDED"
            if portal is None:
                count_run()
            page = Page(client, mail["id"])
            try:
                page.reload()
            finally:
                # A timed-out CDP reply may still mean the reload was sent.
                sleep(MAIL_SETTLE_SECONDS)
            after, _ = mail_tab(targets(port), mail_host)
            return "SESSION_REFRESH_MAIL_RELOADED" if after == "reload" else "SESSION_REFRESH_MAIL_SESSION_ENDED"

    if portal is not None or mail is not None:
        try:
            with cdp(port) as client:
                if portal is not None:
                    count_run()
                    Page(client, portal["id"]).reload()
                    sleep(PORTAL_SETTLE_SECONDS)
                    after, _ = portal_tab(targets(port))
                    codes.append("SESSION_REFRESH_PORTAL_RELOADED" if after == "reload"
                                 else "SESSION_REFRESH_PORTAL_SESSION_ENDED")
                if mail is not None:
                    codes.append(reload_mail(client))
        except OpsError:
            codes.append("SESSION_REFRESH_BROWSER_UNAVAILABLE")
    state["last"] = {"at": started, "codes": codes, "minutes_since_login": minutes_since_login(local, started)}
    atomic_json(local / STATE, state)
    return codes


def run(root: Path) -> int:
    """The `session-refresh` worker action: one refresh under the Easy Login lock (the two never overlap), each
    outcome logged as a fixed code. Exit 0 unless the browser could not be reached."""
    from .cdp_lite import LoopbackCdp
    from .ops_browser import dooray_host, page_targets, slot_for
    from .portal_list_state import ListStateError, poller_lock

    local = Path(root).resolve() / ".local"
    log = SafeLog(local / LOG)
    try:
        with poller_lock(local / LOCK):
            codes = refresh(local, slot_for(root, "portal").port, mail_host=dooray_host(local / "dooray-ui.json"),
                            targets=page_targets, cdp=LoopbackCdp)
    except ListStateError:
        codes = ["SESSION_REFRESH_BUSY"]
    except OpsError:
        codes = ["SESSION_REFRESH_BROWSER_UNAVAILABLE"]
    for code in codes:
        log(code)
        print(code)
    log.close()
    return 1 if "SESSION_REFRESH_BROWSER_UNAVAILABLE" in codes else 0
