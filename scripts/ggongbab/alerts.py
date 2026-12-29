# -*- coding: utf-8 -*-
"""Operator alerts for the resident collectors: fixed codes and numbers, never content.

An alert carries only: component, severity, reason code, last-success age, timestamp and a
recommended operator action. Mail subjects, event text, ids, URLs and account data never
enter it. `evaluate` reads the local operational files; `FileSink` is the local, provider-free
sink (`.local/ops-alerts.json`). An external notifier (toast, mail, messenger) is an owner
decision and plugs in behind the same `emit` interface.

Health targets (owner, 2026-09-28):
  Portal LIST       expected ~60 s   warning > 3 min    critical > 10 min without a success
  Dooray Radar      expected 2-5 min warning > 10 min   critical > 30 min without a success
  Flash candidate   discovered but no cloud dispatch progress for > 10 min -> warning

Two corrections after false alarms on 2026-10-18 (a critical "action needed" toast popped right
after the owner had logged in again, and another during a Wi-Fi blip that healed by itself):
  * "without a success" is counted from the later of the last success and the CURRENT start of
    the running worker. A worker that was just started or resumed has had no time yet to prove
    itself, and its previous success may be hours old (the first scan after the login took 3.5
    minutes). The age shown to the operator is still the true age of the last success.
  * A Portal worker that is running and whose latest code is a network error (transport error,
    timeout, heartbeat write failure) retries by itself and nothing can be done by a person
    about it: it stays a warning, NETWORK_UNSTABLE, until 30 minutes without a success.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

from .ops_storage import atomic_json, read_json

NETWORK_STALE_SECONDS = 1800    # Portal: a network-only outage becomes critical after 30 minutes
# The worker's own codes for "the network failed" (ops_policy.TRANSIENT without WORKER_EXITED).
NETWORK_REASONS = frozenset({
    "PORTAL_LIST_CONNECT_TIMEOUT", "PORTAL_LIST_READ_TIMEOUT", "PORTAL_LIST_CONNECTION_ERROR",
    "PORTAL_LIST_TLS_ERROR", "PORTAL_LIST_CHUNK_READ_ERROR", "PORTAL_LIST_TRANSPORT_UNAVAILABLE",
    "PORTAL_HEARTBEAT_WRITE_FAILED",
})
SLO = {
    "portal": {"expected": 60, "warning": 180, "critical": 600},
    "dooray_radar": {"expected": 180, "warning": 600, "critical": 1800},
    "flash_candidate": {"warning": 600},
}
SEVERITIES = ("healthy", "warning", "critical")
ACTIONS = {
    "none": "no action",
    "wait": "transient; the collector retries on its own",
    "check_network": "check this PC's network connection (Wi-Fi or cable); the collector retries on its own",
    "restart_worker": "run start_ggongbab_workers.cmd after checking the status",
    "login": "complete SSO/MFA in the Ops Chrome; the collector resumes on its own once the login page closes",
    "review_contract": "the list/UI contract changed; re-run calibration before resuming",
    "review_unread": ("the Ops Chrome's Dooray tab itself sent a mail request during a scan (a person opened a mail "
                      "there, or Dooray did); unread mail is skipped, read mail is still collected; "
                      "run radar-allow-unread after checking"),
    "open_browser": "open the dedicated browser for this collector (keep it minimized)",
    "check_dispatch": "check the dispatch token and GitHub Actions; the schedule still runs",
    "investigate": "check the collector status and logs (codes only)",
    "check_actions": "open the failed ggongbab-refresh run in GitHub Actions; the previous feed stays published",
    "fix_config": "fix the operations checkout configuration (.env token/project, calibrated contract), then start it",
}
# Reason codes this module may put in an alert, with the severity floor and the action.
REASONS = {
    "OK": ("healthy", "none"),
    "SCAN_DELAYED": ("warning", "wait"),
    "SCAN_STALE": ("critical", "restart_worker"),
    "NETWORK_UNSTABLE": ("warning", "check_network"),
    "NO_SUCCESS_RECORDED": ("critical", "investigate"),
    "WORKER_NOT_RUNNING": ("critical", "restart_worker"),
    "AUTH_EXPIRED": ("critical", "login"),
    "CONTRACT_CHANGED": ("critical", "review_contract"),
    "UNREAD_RADAR_DISABLED": ("critical", "review_unread"),
    "BROWSER_ABSENT": ("warning", "open_browser"),
    "RETRY_EXHAUSTED": ("critical", "restart_worker"),
    "DISPATCH_FAILED": ("warning", "check_dispatch"),
    "DISPATCH_AUTH_FAILED": ("critical", "check_dispatch"),
    "CANDIDATE_WAITING": ("warning", "check_dispatch"),
    "REFRESH_FAILED": ("critical", "check_actions"),
    "CONFIGURATION_REQUIRED": ("critical", "fix_config"),
    "BROWSER_UNVERIFIED": ("critical", "investigate"),
}


@dataclass(frozen=True)
class Alert:
    component: str
    severity: str
    reason: str
    last_success_age_seconds: Optional[int]
    timestamp: float
    action: str

    @classmethod
    def of(cls, component: str, reason: str, age: Optional[int], now: float, severity: Optional[str] = None):
        if reason not in REASONS:
            reason = "NO_SUCCESS_RECORDED"
        floor, action = REASONS[reason]
        return cls(component, severity or floor, reason, age, round(now, 3), action)


def _age(last_success, now) -> Optional[int]:
    return max(0, int(now - last_success)) if isinstance(last_success, (int, float)) and last_success else None


def _fresh_since(runtime: dict, running: bool) -> Optional[float]:
    """The instant the staleness clock counts from: the later of the last success and, while the
    worker is running, its current start."""
    last = runtime.get("last_success")
    started = runtime.get("started")
    last = last if isinstance(last, (int, float)) and last else 0
    started = started if running and isinstance(started, (int, float)) and started else 0
    return max(last, started) or None


def staleness(component: str, age: Optional[int]) -> tuple[str, str]:
    slo = SLO[component]
    if age is None:
        return "critical", "NO_SUCCESS_RECORDED"
    if age > slo["critical"]:
        return "critical", "SCAN_STALE"
    if age > slo["warning"]:
        return "warning", "SCAN_DELAYED"
    return "healthy", "OK"


# The login latches (ops_policy.LOGIN) all mean the browser holds no usable Portal login - for
# example the Portal tab sits on the KAIST SSO page after the PC slept - so they ask for a login.
PORTAL_HUMAN = {"PORTAL_LIST_AUTH_REQUIRED": "AUTH_EXPIRED", "PORTAL_LIST_REDIRECT_REQUIRES_MANUAL_REVIEW": "AUTH_EXPIRED",
                "PORTAL_SESSION_COOKIE_MISSING_OR_AMBIGUOUS": "AUTH_EXPIRED", "PORTAL_SESSION_COOKIE_UNUSABLE": "AUTH_EXPIRED",
                "PORTAL_CONTEXT_MISSING_OR_AMBIGUOUS": "AUTH_EXPIRED", "PORTAL_SESSION_HANDOFF_FAILED": "AUTH_EXPIRED",
                "PORTAL_UI_CHANGED": "CONTRACT_CHANGED", "OPS_RETRY_EXHAUSTED": "RETRY_EXHAUSTED"}


def portal_alert(runtime: dict, *, running: bool, enabled: bool, now: float, latched: str = "") -> Alert:
    """`latched`: the watchdog's own latch (ops-watchdog.json). When the watchdog itself sees the
    session gone (the Portal's tab back on its login page) the worker has only exited with a transport
    reason and wrote no manual reason, so the phone said "수집이 꺼져 있어요 · 다시 켜 줘" while the
    real need was a login (2026-11-19..22)."""
    age = _age(runtime.get("last_success"), now)                       # what the operator reads
    judged = _age(_fresh_since(runtime, running), now)                 # what the severity rests on
    severity, code = staleness("portal", judged)
    human = PORTAL_HUMAN.get(runtime.get("manual_reason") or "") or PORTAL_HUMAN.get(latched or "")
    if human:
        return Alert.of("portal", human, age, now)
    if enabled and not running and severity != "healthy":
        return Alert.of("portal", "WORKER_NOT_RUNNING", age, now)
    if (code == "SCAN_STALE" and running and judged is not None and judged <= NETWORK_STALE_SECONDS
            and (runtime.get("reason") or "") in NETWORK_REASONS):
        return Alert.of("portal", "NETWORK_UNSTABLE", age, now)
    return Alert.of("portal", code, age, now, severity)


RADAR_HUMAN = {"DOORAY_AUTH_REQUIRED": "AUTH_EXPIRED", "DOORAY_CONTRACT_CHANGED": "CONTRACT_CHANGED",
               "DOORAY_BROWSER_ABSENT": "BROWSER_ABSENT", "DOORAY_CONFIGURATION_REQUIRED": "CONFIGURATION_REQUIRED",
               "DOORAY_BROWSER_UNVERIFIED": "BROWSER_UNVERIFIED"}


def radar_alert(runtime: dict, *, running: bool, enabled: bool, unread_disabled: bool, now: float) -> Alert:
    age = _age(runtime.get("last_success"), now)
    severity, code = staleness("dooray_radar", _age(_fresh_since(runtime, running), now))
    human = RADAR_HUMAN.get(runtime.get("reason") or "")
    if (human in {"AUTH_EXPIRED", "CONTRACT_CHANGED", "CONFIGURATION_REQUIRED", "BROWSER_UNVERIFIED"}
            or (human and severity != "healthy")):
        # A cause whose floor is only a warning (the browser is not open) still becomes critical,
        # and so is reminded, once no scan has succeeded for the critical window: from 2026-10-05
        # to 10-11 the Radar waited a week for a closed Ops Chrome behind one warning.
        floor = REASONS[human][0]
        return Alert.of("dooray_radar", human, age, now, max(floor, severity, key=SEVERITIES.index))
    if enabled and not running and severity != "healthy":
        return Alert.of("dooray_radar", "WORKER_NOT_RUNNING", age, now)
    # A mailbox safety latch must not hide an authentication or collection outage.
    if unread_disabled and severity != "critical":
        return Alert.of("dooray_radar", "UNREAD_RADAR_DISABLED", age, now)
    return Alert.of("dooray_radar", code, age, now, severity)


def dispatch_alert(state: dict, now: float) -> Optional[Alert]:
    result = state.get("last_result") or ""
    if result == "DISPATCH_AUTH_FAILED":
        return Alert.of("dispatch", "DISPATCH_AUTH_FAILED", None, now)
    if result in {"DISPATCH_REJECTED", "DISPATCH_TRANSPORT_FAILED", "DISPATCH_DAILY_CAP"}:
        return Alert.of("dispatch", "DISPATCH_FAILED", None, now)
    return None


def flash_alerts(ledger: dict, now: float) -> list[Alert]:
    """A same-day/flash candidate that no cloud dispatch has picked up within 10 minutes."""
    waiting = [e for e in (ledger.get("pending") or []) if not e.get("dispatched")
               and isinstance(e.get("discovered_at"), (int, float))
               and now - e["discovered_at"] > SLO["flash_candidate"]["warning"]]
    if not waiting:
        return []
    oldest = min(e["discovered_at"] for e in waiting)
    return [Alert.of("flash_candidate", "CANDIDATE_WAITING", int(now - oldest), now)]


def evaluate(local: Path, *, portal_running: bool, radar_running: bool, now: Optional[float] = None) -> list[Alert]:
    """All current alerts from the operational files under .local (read-only)."""
    now = time.time() if now is None else now
    control = read_json(local / "ops-control.json", {"enabled": False, "resume": 0})
    portal = read_json(local / "ops-portal.json", {"last_success": None, "manual_reason": ""})
    latched = read_json(local / "ops-watchdog.json", {}).get("latched") or ""
    alerts = [portal_alert(portal, running=portal_running, enabled=bool(control.get("enabled")), now=now,
                           latched=latched if isinstance(latched, str) else "")]
    radar_control = read_json(local / "radar-control.json", {"enabled": False})
    if radar_control.get("enabled") or (local / "ops-radar.json").exists():
        radar = read_json(local / "ops-radar.json", {"last_success": None, "reason": ""})
        alerts.append(radar_alert(radar, running=radar_running, enabled=bool(radar_control.get("enabled")),
                                  unread_disabled=(local / "radar-unread-disabled.json").exists(), now=now))
    dispatch = dispatch_alert(read_json(local / "dispatch-state.json", {}), now)
    if dispatch:
        alerts.append(dispatch)
    alerts += flash_alerts(read_json(local / "radar-flash.json", {"pending": []}), now)
    return alerts


MAX_SINK_BYTES = 12000     # ops_storage.read_json refuses a state file over 16384 bytes


class FileSink:
    """Local, provider-free sink: the current alerts plus a bounded transition history.

    The file must stay readable by ops_storage.read_json, which refuses anything over 16 KB: on
    2026-10-12 a 200-entry history reached 16,392 bytes, every later emit failed, and no alert
    was written or pushed until it was found the next day. The history is now cut by size as
    well as count, and a file that cannot be read starts a fresh history instead of stopping
    every alert after it."""
    def __init__(self, local: Path, history: int = 50):
        self.path, self.history = Path(local) / "ops-alerts.json", history

    def emit(self, alerts: Iterable[Alert]) -> dict:
        alerts = list(alerts)
        try:
            previous = read_json(self.path, {"alerts": [], "history": []})
        except Exception:
            previous = {"alerts": [], "history": []}
        before = {(a.get("component"), a.get("reason"), a.get("severity")) for a in previous.get("alerts", [])
                  if isinstance(a, dict)}
        now_rows = [asdict(a) for a in alerts]
        changes = [r for r in now_rows if (r["component"], r["reason"], r["severity"]) not in before]
        history = [h for h in previous.get("history", []) if isinstance(h, dict)]
        history = (history + changes)[-self.history:]
        payload = {"observed_at": max((a.timestamp for a in alerts), default=time.time()),
                   "worst": SEVERITIES[max((SEVERITIES.index(a.severity) for a in alerts), default=0)],
                   "alerts": now_rows, "history": history}
        while payload["history"] and len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_SINK_BYTES:
            payload["history"] = payload["history"][1:]
        atomic_json(self.path, payload)
        return payload


def render(alerts: Iterable[Alert]) -> list[str]:
    lines = []
    for a in alerts:
        age = "never" if a.last_success_age_seconds is None else f"{a.last_success_age_seconds}s"
        lines.append(f"{a.severity.upper():8s} {a.component:15s} {a.reason:22s} age={age:>7s}  -> {ACTIONS[a.action]}")
    return lines


def to_json(alerts: Iterable[Alert]) -> str:
    return json.dumps([asdict(a) for a in alerts], ensure_ascii=False)
