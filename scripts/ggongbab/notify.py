# -*- coding: utf-8 -*-
"""Operator push for collector alerts: Telegram (preferred) or authenticated ntfy, and a Windows
toast on the operations PC itself (no account or network; `WindowsToastNotifier`).

The message is built only from the fixed alert fields (component, severity, reason code,
last-success age, timestamp, recommended action) - never a subject, preview, identifier or
URL. Two senders use it:

* the local watchdog (fast, while this PC is on), with the bot token in Windows Credential
  Manager or, on Linux, in a file only this user can read (ops_credentials.py), and the chat id
  in `.local/alert-push.json`;
* the cloud monitor step of the refresh workflow (`cloud_watch.py`), which runs on GitHub
  from the `ggongbab-production` environment and therefore still alerts when this PC is off.

Pushes happen on transitions only (a new or worse alert, and recovery), plus a reminder while
something stays critical, so a stuck collector cannot flood the phone. Provider tokens are
never written to logs, state files or the repository; a failed send returns a fixed code.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

from .alerts import ACTIONS, SEVERITIES, Alert
from .ops_storage import OpsError, atomic_json, read_json

KST = timezone(timedelta(hours=9))
TELEGRAM_API = "https://api.telegram.org"
TOKEN_TARGET = "babdoduk/alert-telegram"
CONNECTION_TEST_MESSAGE = "✅ Babdoduk monitoring connected\n\ncomponent: operations\nstatus: healthy"
NTFY_TOKEN_TARGET = "babdoduk/alert-ntfy"
REMIND_CRITICAL_SECONDS = 6 * 3600
RETRY_AFTER_FAILURE_SECONDS = 300
WARNING_DEBOUNCE_SECONDS = 600
TIMEOUT_SECONDS = 10
UA = "BabdodukOpsAlert/1.0 (+https://github.com/joshualikaist/Babdoduk)"

SENT = "PUSH_SENT"
NOT_CONFIGURED = "PUSH_NOT_CONFIGURED"
AUTH_FAILED = "PUSH_AUTH_FAILED"
REJECTED = "PUSH_REJECTED"
TRANSPORT_FAILED = "PUSH_TRANSPORT_FAILED"
NOTHING = "PUSH_NOTHING_NEW"
BACKOFF = "PUSH_BACKOFF"
FAILURES = frozenset({AUTH_FAILED, REJECTED, TRANSPORT_FAILED})

LABEL = {"healthy": "OK", "warning": "WARNING", "critical": "CRITICAL"}
COMPONENT = {"portal": "Portal LIST", "dooray_radar": "Dooray Radar", "dispatch": "Cloud trigger",
             "flash_candidate": "Flash candidate", "cloud_refresh": "Cloud refresh"}


def _age(seconds: Optional[int]) -> str:
    if seconds is None:
        return "no success recorded"
    if seconds < 120:
        return f"last success {seconds}s ago"
    if seconds < 7200:
        return f"last success {seconds // 60} min ago"
    return f"last success {seconds // 3600} h {seconds % 3600 // 60} min ago"


def format_message(changes: Iterable[Alert], *, source: str, recovered: Iterable[str] = ()) -> str:
    """Plain text from fixed fields only. `source` is "local PC" or "cloud monitor"."""
    lines = []
    for a in changes:
        lines.append(f"{LABEL.get(a.severity, a.severity.upper())} · {COMPONENT.get(a.component, a.component)} · "
                     f"{a.reason} · {_age(a.last_success_age_seconds)}")
        lines.append(f"  → {ACTIONS.get(a.action, a.action)}")
    for component in recovered:
        lines.append(f"RECOVERED · {COMPONENT.get(component, component)}")
    stamp = datetime.now(KST).strftime("%m-%d %H:%M KST")
    return "[Babdoduk ops] " + source + " · " + stamp + "\n" + "\n".join(lines)


class TelegramNotifier:
    """Bot API sendMessage. The token is part of the URL, so it never reaches an exception
    message, a log line or a returned value."""

    def __init__(self, token: str, chat_id: str, opener: Callable = urllib.request.urlopen):
        self._token, self.chat_id, self._opener = token, str(chat_id), opener

    def send(self, text: str, markup: Optional[dict] = None) -> str:
        """`markup`: Telegram buttons (reply_markup), for example easy_login.request_markup."""
        payload = {"chat_id": self.chat_id, "text": text[:4000], "disable_web_page_preview": True}
        if markup:
            payload["reply_markup"] = markup
        body = json.dumps(payload).encode()
        request = urllib.request.Request(f"{TELEGRAM_API}/bot{self._token}/sendMessage", data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": UA})
        return _post(request, self._opener)



class LocalTelegramNotifier(TelegramNotifier):
    """This PC's Telegram push (2026-10-29). Since 2026-11-12 it has its own plain wording (format_phone):
    the owner found the toast wording hard to follow ("이렇게 오는 말들 중에서 조금 이해하기 어려운 것들이
    많아"), so the phone says what happened, what it means for the site and what to do, without commands.

    An unread-latch alert also gets a 🔓 button (unread_button_id), carried out by the ops agent like its
    own ✅ question (ops_agent.Agent.apply).

    `login_button` (Easy Login is enabled on this PC, easy_login.enabled): a login alert also gets
    the 🔑 button, which asks this PC to open the login page again and send a new code (owner
    2026-10-31: "로그인 버튼이 있으면 누를게")."""

    def __init__(self, token: str, chat_id: str, opener: Callable = urllib.request.urlopen, *, login_button: bool = False,
                 local: Optional[Path] = None):
        super().__init__(token, chat_id, opener)
        self.login_button, self.local = login_button, (Path(local) if local is not None else None)

    def _login(self, changes) -> bool:
        return self.login_button and any(a.action == "login" for a in changes)

    def render(self, changes, recovered) -> str:
        text = format_phone(changes, recovered, login_button=self._login(changes))
        if self.local and any(a.action == "review_unread" for a in changes):
            incident = unread_incident(self.local)
            if incident:
                stamp = datetime.fromtimestamp(incident["at"], KST).strftime("%m-%d %H:%M")
                text += f"\n잠긴 검사 시작 · {stamp} (해결 전에는 6시간마다 다시 알려요)"
        return text

    def markup(self, changes) -> Optional[dict]:
        rows = []
        if self._login(changes):
            from .easy_login import request_markup
            rows += request_markup()["inline_keyboard"]
        unread = unread_button_id(self.local) if self.local is not None else None
        if unread and any(a.action == "review_unread" for a in changes):
            incident = unread_incident(self.local)
            if incident:
                rows.append([{"text": "🔕 이번 알림만 끄기 · 잠금 유지",
                              "callback_data": f"agent:no:m{incident['at']}"}])
            rows.append([{"text": "🔓 풀기", "callback_data": f"agent:ok:{unread}"}])
        return {"inline_keyboard": rows} if rows else None

class NtfyNotifier:
    """Authenticated ntfy (access token), e.g. a reserved topic on ntfy.sh or a self-hosted server."""

    def __init__(self, server: str, topic: str, token: str, opener: Callable = urllib.request.urlopen):
        self.url, self._token, self._opener = server.rstrip("/") + "/" + topic, token, opener

    def send(self, text: str, markup: Optional[dict] = None) -> str:
        critical = "CRITICAL" in text      # ntfy has no Telegram buttons: `markup` is ignored
        request = urllib.request.Request(self.url, data=text.encode("utf-8"), method="POST", headers={
            "Authorization": f"Bearer {self._token}", "Title": "Babdoduk ops", "User-Agent": UA,
            "Priority": "urgent" if critical else "default", "Tags": "rotating_light" if critical else "warning"})
        return _post(request, self._opener)


def _post(request, opener) -> str:
    try:
        with opener(request, timeout=TIMEOUT_SECONDS) as response:
            status = int(getattr(response, "status", 0) or response.getcode())
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
    except (urllib.error.URLError, TimeoutError, OSError):
        return TRANSPORT_FAILED
    finally:
        request.headers.pop("Authorization", None)
    if 200 <= status < 300:
        return SENT
    return AUTH_FAILED if status in (401, 403, 404) else REJECTED


UNREAD_LATCH = "radar-unread-disabled.json"
UNREAD_MUTE = "unread-muted.json"


def unread_incident(local: Path) -> Optional[dict]:
    """The scan timestamp and reason only. Never copy the browser request list."""
    try:
        latch = read_json(local / UNREAD_LATCH, {})
    except OpsError:
        return None
    at = latch.get("at")
    if (latch.get("reason") == "DOORAY_UNREAD_INVARIANT_BROKEN"
            and type(at) in (int, float) and 0 < at < 100_000_000_000):
        return {"at": at, "reason": latch["reason"]}
    return None


def mute_unread(local: Path, button: str, now: float) -> bool:
    """The button binds to the full original timestamp, even within the same second."""
    incident = unread_incident(local)
    if not incident or incident["at"] > now or button != f"m{incident['at']}":
        return False
    atomic_json(local / UNREAD_MUTE, dict(incident, muted=True))
    return True


def reviewed_unread(local: Path, now: float) -> bool:
    """An explicit mute does not certify that the operator diagnosed the cause."""
    incident = unread_incident(local)
    if not incident or incident["at"] > now:
        return False
    for filename, flag in ((UNREAD_MUTE, "muted"), ("unread-reviewed.json", "reviewed")):
        try:
            ack = read_json(local / filename, {})
        except OpsError:
            continue
        if (ack.get(flag) is True and ack.get("at") == incident["at"]
                and ack.get("reason") == incident["reason"]):
            return True
    return False


class PushPolicy:
    """Which alerts deserve a push. Critical: at once, then a reminder every 6 hours while it
    lasts. Warning: only after it has persisted for 10 minutes, so a scan that is briefly late
    (for example right after sleep) never reaches the phone. Recovery: only for a component
    whose alert was actually pushed."""

    def __init__(self, state_path: Path, remind_seconds: int = REMIND_CRITICAL_SECONDS,
                 warning_after_seconds: int = WARNING_DEBOUNCE_SECONDS, critical_after_seconds: int = 0):
        self.path, self.remind, self.warning_after = Path(state_path), remind_seconds, warning_after_seconds
        self.critical_after = critical_after_seconds

    def select(self, alerts: list[Alert], now: float) -> tuple[list[Alert], list[str], dict]:
        state = read_json(self.path, {"open": {}})
        opened: dict = dict(state.get("open") or {})
        changes, next_open = [], {}
        for a in alerts:
            if a.severity == "healthy":
                continue
            key = f"{a.reason}:{a.severity}"
            before = opened.get(a.component) or {}
            same = before.get("key") == key
            first_seen = float(before.get("first_seen") or now) if same else now
            sent_at = before.get("sent_at") if same else None
            eligible = now - first_seen >= (self.critical_after if a.severity == "critical" else self.warning_after)
            due = sent_at is None or (a.severity == "critical" and now - float(sent_at) >= self.remind)
            # Keep the critical state, first delivery and recovery. Only repeat reminders
            # for the exact acknowledged latch are redundant. A new latch needs its own send.
            if a.reason == "UNREAD_RADAR_DISABLED" and sent_at is not None:
                if reviewed_unread(self.path.parent, now):
                    due = False
                elif due is False:
                    try:
                        at = read_json(self.path.parent / UNREAD_LATCH, {}).get("at")
                        due = type(at) in (int, float) and float(sent_at) < at <= now
                    except (OpsError, AttributeError, OSError, TypeError, ValueError):
                        pass
            if eligible and due:
                changes.append(a)
                sent_at = now
            next_open[a.component] = {"key": key, "severity": a.severity, "first_seen": first_seen,
                                      "sent_at": sent_at}
        recovered = [c for c, row in opened.items() if c not in next_open and row.get("sent_at") is not None]
        return changes, recovered, {"open": next_open}

    def commit(self, next_state: dict, result: str, now: float) -> None:
        next_state = dict(next_state, last_result=result, last_attempt=now)
        atomic_json(self.path, next_state)


def push(alerts: Iterable[Alert], notifier, policy: PushPolicy, *, source: str,
         now: Optional[float] = None) -> str:
    """Send what the policy selects. The state advances only after a successful send, so a
    failed push is retried on the next evaluation."""
    now = time.time() if now is None else now
    if notifier is None:
        return NOT_CONFIGURED
    last = read_json(policy.path, {})
    if last.get("last_result") in FAILURES and now - float(last.get("last_attempt") or 0) < RETRY_AFTER_FAILURE_SECONDS:
        return BACKOFF
    changes, recovered, next_state = policy.select(list(alerts), now)
    if not changes and not recovered:
        policy.commit(next_state, last.get("last_result") or NOTHING, float(last.get("last_attempt") or 0))
        return NOTHING
    render = getattr(notifier, "render", None)
    text = render(changes, recovered) if render else format_message(changes, source=source, recovered=recovered)
    markup = getattr(notifier, "markup", None)
    buttons = markup(changes) if markup else None
    result = notifier.send(text, markup=buttons) if buttons else notifier.send(text)
    if result == SENT:
        policy.commit(next_state, result, now)
    else:
        # Keep the previous open state so the same alerts are selected again after the backoff.
        policy.commit({"open": last.get("open") or {}}, result, now)
    return result


# --- local configuration (this PC) ------------------------------------------------------
def local_notifier(local: Path, *, read_credential: Optional[Callable[[str], Optional[str]]] = None):
    """Telegram (or ntfy) from `.local/alert-push.json` plus a token from this PC's credential store
    (ops_credentials.py), or None."""
    config = read_json(Path(local) / "alert-push.json", {})
    if read_credential is None:
        from .ops_credentials import read_credential
    provider = config.get("provider")
    if provider == "telegram" and config.get("chat_id"):
        token = read_credential(TOKEN_TARGET)
        if not token:
            return None
        from .easy_login import enabled
        return LocalTelegramNotifier(token, config["chat_id"], login_button=enabled(Path(local))[0], local=Path(local))
    if provider == "ntfy" and config.get("server") and config.get("topic"):
        token = read_credential(NTFY_TOKEN_TARGET)
        return NtfyNotifier(config["server"], config["topic"], token) if token else None
    return None


def push_local(local: Path, alerts: Iterable[Alert], *, now: Optional[float] = None,
               notifier=None, toast=None) -> str:
    """The external push (if configured) and, when the watchdog passes one, the Windows toast,
    each with its own state file. Returns the external push's result. Since 2026-10-29 the phone,
    like the toast, waits out a critical that heals within TOAST_CRITICAL_AFTER_SECONDS."""
    alerts = list(alerts)
    notifier = notifier if notifier is not None else local_notifier(local)
    result = push(alerts, notifier, PushPolicy(Path(local) / "alert-push-state.json",
                                               critical_after_seconds=TOAST_CRITICAL_AFTER_SECONDS),
                  source="local PC", now=now)
    if toast is not None:
        push(alerts, toast, PushPolicy(Path(local) / TOAST_STATE, critical_after_seconds=TOAST_CRITICAL_AFTER_SECONDS),
             source="local PC", now=now)
    return result


# --- the owner's phone (owner 2026-11-12) -------------------------------------------------
# Short plain Korean for a non-developer: what happened, what it means for the site, what to do. No commands,
# file names, reason codes or English product names; the owner can ask the ops agent about anything.
PHONE_COMPONENT = {"portal": "포털", "dooray_radar": "두레이 메일", "dispatch": "사이트 올리기 요청",
                   "flash_candidate": "새 꽁밥 후보", "cloud_refresh": "사이트 자동 갱신"}
PHONE_WHAT = {
    "AUTH_EXPIRED": "로그인이 풀렸어요", "WORKER_NOT_RUNNING": "수집이 꺼져 있어요",
    "SCAN_STALE": "한동안 새 글을 못 가져왔어요", "SCAN_DELAYED": "조금 늦어지고 있어요",
    "NO_SUCCESS_RECORDED": "제대로 가져온 기록이 없어요", "BROWSER_ABSENT": "운영 컴퓨터 크롬이 꺼졌어요",
    "BROWSER_UNVERIFIED": "운영 컴퓨터 크롬을 확인하지 못했어요", "RETRY_EXHAUSTED": "계속 실패하고 있어요",
    "CONTRACT_CHANGED": "화면이 바뀌어 읽지 못해요", "UNREAD_RADAR_DISABLED": "수집 중 메일 요청이 감지돼 안 읽은 메일 처리를 멈췄어요",
    "CONFIGURATION_REQUIRED": "설정이 빠져 있어요", "DISPATCH_FAILED": "요청이 실패했어요",
    "DISPATCH_AUTH_FAILED": "요청이 거절됐어요", "CANDIDATE_WAITING": "사이트에 올라가길 기다려요",
    "REFRESH_FAILED": "실패했어요", "NETWORK_UNSTABLE": "인터넷이 불안정해요",
}
PHONE_SITE = {"UNREAD_RADAR_DISABLED": "읽은 메일은 계속 가져와요. 메일은 개인용 크롬 프로필에서 열어 주세요."}
PHONE_SITE_DEFAULT = "새 꽁밥만 늦어지고, 사이트는 그대로예요."
PHONE_TODO = {
    "login": "운영 컴퓨터에 원격 접속해 크롬에서 로그인",
    "wait": "없어요. 저절로 다시 해요",
    "check_network": "없어요. 오래가면 운영 컴퓨터 인터넷 확인",
    "restart_worker": "\"다시 켜 줘\"라고 보내기",
    "open_browser": "클로드에게 \"크롬 꺼졌대\"라고 알리기",
    "review_contract": "클로드에게 \"화면 바뀌었대\"라고 알리기",
    "review_unread": "직접 열었다면 「🔓 풀기」, 기억이 안 나면 잠금을 유지하고 \"왜 멈췄어?\"라고 보내기",
    "investigate": "\"무슨 일이야?\"라고 보내기",
    "check_dispatch": "없어요. 계속되면 클로드에게 알리기",
    "check_actions": "클로드에게 알리기",
    "fix_config": "클로드에게 \"설정 빠졌대\"라고 알리기",
}
PHONE_LOGIN_TODO = "아래 「🔑 로그인 요청」 누르고 휴대폰에서 승인"
OWNER_ACTIONS = frozenset({"login", "review_unread", "restart_worker", "investigate"})
QUIET_ACTIONS = frozenset({"wait", "check_network", "none"})
PHONE_ASK = "모르는 건 그냥 물어보세요"


def format_phone(changes: Iterable[Alert], recovered: Iterable[str] = (), *, login_button: bool = False,
                 source: str = "운영 컴퓨터", now: Optional[float] = None) -> str:
    """The Telegram text, from the fixed alert fields only: per alert one line of what happened (🔴 the
    owner can act, 🟡 nothing to do, 🟠 a developer must fix it), one of what it means for the site and
    one 👉 of what to do (owner 2026-11-12: "조금 긴거 같아서 간추려")."""
    changes, recovered = list(changes), list(recovered)
    blocks = []
    for a in changes:
        mark = "🔴" if a.action in OWNER_ACTIONS else ("🟡" if a.action in QUIET_ACTIONS else "🟠")
        todo = PHONE_LOGIN_TODO if a.action == "login" and login_button else PHONE_TODO.get(a.action, PHONE_TODO["investigate"])
        blocks.append(f"{mark} {PHONE_COMPONENT.get(a.component, a.component)}: "
                      f"{PHONE_WHAT.get(a.reason, PHONE_WHAT['NO_SUCCESS_RECORDED'])}\n"
                      f"{PHONE_SITE.get(a.reason, PHONE_SITE_DEFAULT)}\n👉 할 일: {todo}")
    blocks += [f"✅ {PHONE_COMPONENT.get(c, c)}: 다시 괜찮아요" for c in recovered]
    stamp = datetime.fromtimestamp(time.time() if now is None else now, KST).strftime("%m-%d %H:%M")
    tail = (PHONE_ASK + " · " if changes else "") + f"{stamp} {source}"
    return "\n\n".join(blocks) + "\n\n" + tail


def unread_button_id(local: Path) -> Optional[str]:
    """The 🔓 button's id for the unread latch that is set now ("u" + the second it was set), so a tap on
    an old alert's button never clears a later latch. None when no latch is set."""
    try:
        at = read_json(Path(local) / UNREAD_LATCH, {}).get("at")
    except Exception:  # noqa: BLE001 - an unreadable latch gets no button
        return None
    return f"u{int(at)}" if isinstance(at, (int, float)) and at > 0 else None


# --- Windows toast on this PC (owner decision 2026-10-12) ---------------------------------
# No account, token or network: PowerShell shows the toast through the Windows toast API under
# PowerShell's own app id, with no window and without taking focus. The text is fixed Korean
# wording keyed by component, reason and action - never a subject, title, id or URL.
TOAST_CONFIG = "alert-toast.json"        # {"enabled": false} turns the toast off
TOAST_STATE = "alert-toast-state.json"
TOAST_CRITICAL_AFTER_SECONDS = 300       # a scan that is only late right after the PC wakes, a login or a
                                         # restart stays quiet (2026-10-18: 180 s popped a false "action needed")
TOAST_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
TOAST_COMPONENT = {"portal": "Portal 공지 수집", "dooray_radar": "Dooray 메일 레이더", "dispatch": "클라우드 갱신 요청",
                   "flash_candidate": "새 꽁밥 후보", "cloud_refresh": "클라우드 갱신"}
TOAST_REASON = {
    "AUTH_EXPIRED": "로그인 만료", "WORKER_NOT_RUNNING": "작업 멈춤", "SCAN_STALE": "수집 멈춤",
    "SCAN_DELAYED": "수집 지연", "NO_SUCCESS_RECORDED": "성공 기록 없음", "BROWSER_ABSENT": "운영 Chrome 없음",
    "BROWSER_UNVERIFIED": "운영 Chrome 확인 불가", "RETRY_EXHAUSTED": "재시도 횟수 소진",
    "CONTRACT_CHANGED": "화면 구조 변경", "UNREAD_RADAR_DISABLED": "읽지 않은 메일 보호로 중지",
    "CONFIGURATION_REQUIRED": "설정 필요", "DISPATCH_FAILED": "갱신 요청 실패",
    "DISPATCH_AUTH_FAILED": "갱신 요청 인증 실패", "CANDIDATE_WAITING": "후보가 갱신을 기다림",
    "REFRESH_FAILED": "클라우드 갱신 실패", "NETWORK_UNSTABLE": "네트워크 불안정",
}
TOAST_ACTION = {
    "login": "운영 Chrome에서 직접 로그인하세요. 로그인 화면이 닫히면 저절로 다시 시작합니다.",
    "wait": "잠시 뒤 저절로 다시 시도합니다.",
    "restart_worker": "상태를 확인한 뒤 start_ggongbab_workers.cmd를 실행하세요.",
    "open_browser": "start_ops_browser.cmd로 운영 Chrome을 여세요.",
    "review_contract": "화면 구조가 바뀌었습니다. 보정한 뒤 다시 시작하세요.",
    # 2026-10-31: the owner saw "화면 구조가 바뀌었습니다" for this latch, which was not the cause.
    "review_unread": ("운영 Chrome의 Dooray 탭에서 수집 중에 메일 요청이 나가 안 읽은 메일 읽기를 멈췄습니다"
                      "(그 탭에서 메일을 직접 열면 생깁니다). 읽은 메일은 계속 수집합니다. "
                      "확인한 뒤 radar-allow-unread를 실행하세요."),
    "investigate": "status_ggongbab_workers.cmd로 상태를 확인하세요.",
    "check_dispatch": "GitHub Actions와 갱신 요청 설정을 확인하세요.",
    "check_actions": "GitHub Actions에서 실패한 ggongbab-refresh 실행을 확인하세요.",
    "fix_config": "운영 사본 설정을 고친 뒤 다시 시작하세요.",
    "check_network": "이 PC의 인터넷 연결(Wi-Fi나 유선)을 확인하세요. 수집기는 저절로 다시 시도합니다.",
}
# The same actions in the Linux operations checkout's commands (scripts/linux/ops.sh).
LINUX_TOAST_ACTION = dict(TOAST_ACTION,
    login="원격 데스크톱으로 이 PC에 접속해 운영 Chrome에서 직접 로그인하세요. Chrome이 없으면 저절로 열립니다. "
          "로그인 화면이 닫히면 저절로 다시 시작합니다.",
    restart_worker="상태를 확인한 뒤 scripts/linux/ops.sh start를 실행하세요.",
    open_browser="scripts/linux/ops.sh browser-start로 운영 Chrome을 여세요.",
    investigate="scripts/linux/ops.sh status로 상태를 확인하세요.",
    review_unread=("운영 Chrome의 Dooray 탭에서 수집 중에 메일 요청이 나가 안 읽은 메일 읽기를 멈췄습니다"
                   "(그 탭에서 메일을 직접 열면 생깁니다). 읽은 메일은 계속 수집합니다. "
                   "확인한 뒤 scripts/linux/ops.sh run radar-allow-unread를 실행하세요."),
)
TOAST_SCRIPT = r"""$ErrorActionPreference = 'Stop'
$enc = [Text.Encoding]::UTF8
$title = [Security.SecurityElement]::Escape($enc.GetString([Convert]::FromBase64String('@TITLE@')))
$body = [Security.SecurityElement]::Escape($enc.GetString([Convert]::FromBase64String('@BODY@')))
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
[void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$title</text><text>$body</text></binding></visual></toast>")
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('@APP@').Show($toast)
"""


def format_toast(changes: Iterable[Alert], recovered: Iterable[str] = (), *,
                 actions: Optional[dict] = None) -> tuple[str, str]:
    """(title, body) in Korean from fixed fields only."""
    actions = TOAST_ACTION if actions is None else actions
    changes = list(changes)
    if any(a.severity == "critical" for a in changes):
        title = "밥도둑 운영: 조치가 필요합니다"
    elif changes:
        title = "밥도둑 운영: 확인이 필요합니다"
    else:
        title = "밥도둑 운영: 다시 정상입니다"
    lines = []
    for a in changes:
        lines.append(f"{TOAST_COMPONENT.get(a.component, a.component)} · {TOAST_REASON.get(a.reason, a.reason)}")
        lines.append(actions.get(a.action, ACTIONS.get(a.action, a.action)))
    lines += [f"{TOAST_COMPONENT.get(c, c)} · 다시 정상" for c in recovered]
    return title, "\n".join(lines)


class WindowsToastNotifier:
    """A toast in the Windows notification centre of this PC."""

    def __init__(self, run: Optional[Callable] = None):
        self._run = run

    @staticmethod
    def render(changes, recovered) -> tuple[str, str]:
        return format_toast(changes, recovered)

    def send(self, message) -> str:
        import base64
        import subprocess
        title, body = message if isinstance(message, tuple) else ("밥도둑 운영", str(message))
        encode = lambda text: base64.b64encode(text.encode("utf-8")).decode("ascii")  # noqa: E731
        script = (TOAST_SCRIPT.replace("@TITLE@", encode(title[:120])).replace("@BODY@", encode(body[:600]))
                  .replace("@APP@", TOAST_APP_ID))
        command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-EncodedCommand", base64.b64encode(script.encode("utf-16-le")).decode("ascii")]
        try:
            done = (self._run or subprocess.run)(command, capture_output=True, timeout=30,
                                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return TRANSPORT_FAILED
        return SENT if done.returncode == 0 else TRANSPORT_FAILED


class Toast(tuple):
    """(title, body) that also says how loud it should be. `level` is "critical", "warning" or
    "recovered"; `sticky` means that only a person can fix it (login, contract, browser,
    configuration), so it stays until dismissed or replaced."""

    def __new__(cls, title, body, level="warning", sticky=False):
        item = super().__new__(cls, (title, body))
        item.level, item.sticky = level, sticky
        return item


STICKY_ACTIONS = frozenset({"login", "review_contract", "review_unread", "fix_config", "open_browser"})
_GDBUS_NOTIFY = ("gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
                 "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.Notify")


def _gv_string(text: str) -> str:
    """A GVariant text-format string literal: backslash, quote and newline escaped, controls dropped."""
    text = "".join(ch for ch in str(text) if ch == "\n" or ch >= " ")
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"


class NotifySendNotifier:
    """The desktop notification of this Linux PC, in ONE slot.

    Each toast goes out through the freedesktop `Notify` call (`gdbus`) with `replaces_id` set to
    the previous toast's id (kept in `.local/alert-toast-id.json`), so a new message REPLACES the old
    one instead of standing next to it: the recovery message ("다시 정상입니다", transient, it leaves
    no entry behind) takes the place of a stale "조치가 필요합니다". On 2026-10-18 three critical toasts
    stacked up in the notification list long after the problems had healed on their own.
    Only a critical alert that a person must act on (login, contract, browser, configuration) is
    sticky; anything else expires. If `gdbus` fails, plain `notify-send` is used."""

    APP = "밥도둑 운영"
    ID_FILE = "alert-toast-id.json"
    ID_MAX_AGE_SECONDS = 24 * 3600

    def __init__(self, run: Optional[Callable] = None, executable: str = "notify-send", state: Optional[Path] = None,
                 clock: Callable[[], float] = time.time):
        self._run, self._executable, self._state, self._clock = run, executable, state, clock

    @staticmethod
    def render(changes, recovered) -> Toast:
        changes = list(changes)
        title, body = format_toast(changes, recovered, actions=LINUX_TOAST_ACTION)
        critical = [a for a in changes if a.severity == "critical"]
        level = "critical" if critical else ("warning" if changes else "recovered")
        return Toast(title, body, level, any(a.action in STICKY_ACTIONS for a in critical))

    def _known_id(self) -> int:
        if self._state is None:
            return 0
        try:
            row = read_json(self._state, {})
            known, at = row.get("id"), row.get("at")
            if type(known) is int and known > 0 and isinstance(at, (int, float)) and 0 <= self._clock() - at < self.ID_MAX_AGE_SECONDS:
                return known
        except Exception:
            pass
        return 0

    def _remember(self, notification_id: int) -> None:
        if self._state is None:
            return
        try:
            atomic_json(self._state, {"id": notification_id, "at": round(self._clock(), 3)})
        except Exception:
            pass

    def send(self, message) -> str:
        import re
        import subprocess
        title, body = message[:2] if isinstance(message, tuple) else ("밥도둑 운영", str(message))
        level, sticky = getattr(message, "level", "warning"), bool(getattr(message, "sticky", False))
        stamp = datetime.fromtimestamp(self._clock(), KST).strftime("%H:%M")
        title, body = title[:120], ((body + "\n") if body else "")[:560] + f"({stamp} 기준)"
        transient = level == "recovered"
        expire = 0 if sticky else (6000 if transient else 20000)
        run = self._run or (lambda command, **kw: subprocess.run(command, capture_output=True, text=True, **kw))
        hints = "{'urgency': <byte %d>%s}" % (2 if sticky else 1, ", 'transient': <true>" if transient else "")
        try:
            done = run([*_GDBUS_NOTIFY, self.APP, str(self._known_id()), "", _gv_string(title), _gv_string(body),
                        "@as []", hints, str(expire)], timeout=15)
            found = re.search(r"uint32 (\d+)", str(getattr(done, "stdout", "") or ""))
            if done.returncode == 0 and found:
                self._remember(int(found.group(1)))
                return SENT
        except (OSError, subprocess.SubprocessError):
            pass
        command = [self._executable, f"--app-name={self.APP}", f"--urgency={'critical' if sticky else 'normal'}",
                   f"--expire-time={expire}"]
        if transient:
            command.append("--hint=byte:transient:1")
        try:
            done = run([*command, "--", title, body], timeout=30)
        except (OSError, subprocess.SubprocessError):
            return TRANSPORT_FAILED
        return SENT if done.returncode == 0 else TRANSPORT_FAILED


def local_toast(local: Path, *, windows: Optional[bool] = None, linux: Optional[bool] = None):
    """The desktop notification of this PC (Windows toast, or `notify-send` on Linux) unless
    `.local/alert-toast.json` says {"enabled": false}."""
    import os
    import shutil
    import sys
    windows = os.name == "nt" if windows is None else windows
    if linux is None:
        linux = sys.platform.startswith("linux") and shutil.which("notify-send") is not None
    if read_json(Path(local) / TOAST_CONFIG, {}).get("enabled", True) is False:
        return None
    if windows:
        return WindowsToastNotifier()
    if linux:
        return NotifySendNotifier(state=Path(local) / NotifySendNotifier.ID_FILE)
    return None
