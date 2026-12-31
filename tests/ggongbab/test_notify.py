# -*- coding: utf-8 -*-
"""External alert push: fixed fields only, transitions not ticks, tokens never leaked. Fakes only."""
from __future__ import annotations

import io
import json
import urllib.error

import pytest

from ggongbab import cloud_watch, notify
from ggongbab.alerts import Alert

NOW = 2_000_000_000.0
TOKEN = "123456789:SYNTHETIC_TOKEN_NOT_REAL_abcdefghijklmnop"
PRIVATE = "SYNTHETIC-PRIVATE-SUBJECT"


class Opener:
    def __init__(self, status=200, error=None):
        self.status, self.error, self.requests = status, error, []

    def __call__(self, request, timeout):
        self.requests.append({"url": request.full_url, "headers": dict(request.header_items()),
                              "body": request.data.decode("utf-8")})
        if self.error:
            raise self.error
        if self.status >= 400:
            raise urllib.error.HTTPError(request.full_url, self.status, "x", {}, io.BytesIO(b""))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Recorder:
    def __init__(self, result=notify.SENT):
        self.result, self.messages = result, []

    def send(self, text):
        self.messages.append(text)
        return self.result


def crit(component="portal", reason="SCAN_STALE", age=900):
    return Alert.of(component, reason, age, NOW)


def warn(component="portal", age=200):
    return Alert.of(component, "SCAN_DELAYED", age, NOW)


def ok(component="portal"):
    return Alert.of(component, "OK", 10, NOW)


def test_telegram_sends_fixed_fields_and_never_returns_the_token():
    opener = Opener()
    result = notify.TelegramNotifier(TOKEN, "4242", opener).send(notify.format_message([crit()], source="local PC"))
    assert result == notify.SENT
    body = json.loads(opener.requests[0]["body"])
    assert body["chat_id"] == "4242" and "CRITICAL · Portal LIST · SCAN_STALE · last success 15 min ago" in body["text"]
    assert TOKEN not in body["text"] and TOKEN not in result


@pytest.mark.parametrize("status,error,expected", [(401, None, notify.AUTH_FAILED), (404, None, notify.AUTH_FAILED),
                                                   (429, None, notify.REJECTED),
                                                   (0, urllib.error.URLError("down"), notify.TRANSPORT_FAILED)])
def test_send_failures_are_fixed_codes(status, error, expected):
    assert notify.TelegramNotifier(TOKEN, "1", Opener(status, error)).send("x") == expected


def test_ntfy_is_authenticated_and_marks_critical_urgent():
    opener = Opener()
    notify.NtfyNotifier("https://ntfy.example.invalid/", "babdoduk-ops", "tk_SYNTHETIC", opener).send(
        notify.format_message([crit()], source="cloud monitor"))
    request = opener.requests[0]
    assert request["url"] == "https://ntfy.example.invalid/babdoduk-ops"
    assert request["headers"]["Priority"] == "urgent"


def test_message_has_no_room_for_private_text():
    a = Alert.of("dooray_radar", PRIVATE, 30, NOW)
    text = notify.format_message([a], source="local PC")
    assert PRIVATE not in text and "NO_SUCCESS_RECORDED" in text


def test_critical_pushes_once_then_reminds_after_six_hours_and_reports_recovery(tmp_path):
    policy, sink = notify.PushPolicy(tmp_path / "state.json"), Recorder()
    assert notify.push([crit()], sink, policy, source="local PC", now=NOW) == notify.SENT
    assert notify.push([crit()], sink, policy, source="local PC", now=NOW + 15) == notify.NOTHING
    assert notify.push([crit()], sink, policy, source="local PC", now=NOW + 6 * 3600 + 1) == notify.SENT
    assert notify.push([ok()], sink, policy, source="local PC", now=NOW + 7 * 3600) == notify.SENT
    assert "RECOVERED · Portal LIST" in sink.messages[-1] and len(sink.messages) == 3


def test_a_brief_warning_never_reaches_the_phone_but_a_lasting_one_does(tmp_path):
    policy, sink = notify.PushPolicy(tmp_path / "state.json"), Recorder()
    assert notify.push([warn()], sink, policy, source="local PC", now=NOW) == notify.NOTHING
    assert notify.push([ok()], sink, policy, source="local PC", now=NOW + 60) == notify.NOTHING
    assert notify.push([warn()], sink, policy, source="local PC", now=NOW + 120) == notify.NOTHING
    assert notify.push([warn()], sink, policy, source="local PC", now=NOW + 120 + 601) == notify.SENT
    assert sink.messages and "WARNING" in sink.messages[0]


def test_escalation_to_critical_pushes_immediately(tmp_path):
    policy, sink = notify.PushPolicy(tmp_path / "state.json"), Recorder()
    notify.push([warn()], sink, policy, source="local PC", now=NOW)
    assert notify.push([crit()], sink, policy, source="local PC", now=NOW + 30) == notify.SENT


def test_a_failed_push_backs_off_then_retries_the_same_alert(tmp_path):
    policy, failing = notify.PushPolicy(tmp_path / "state.json"), Recorder(notify.TRANSPORT_FAILED)
    assert notify.push([crit()], failing, policy, source="local PC", now=NOW) == notify.TRANSPORT_FAILED
    assert notify.push([crit()], failing, policy, source="local PC", now=NOW + 15) == notify.BACKOFF
    working = Recorder()
    assert notify.push([crit()], working, policy, source="local PC", now=NOW + 301) == notify.SENT


def test_not_configured_is_a_no_op(tmp_path):
    assert notify.push_local(tmp_path, [crit()], now=NOW, notifier=None) in (notify.NOT_CONFIGURED,)
    assert not (tmp_path / "alert-push-state.json").exists()


def test_local_notifier_needs_both_config_and_a_stored_token(tmp_path):
    assert notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN) is None
    (tmp_path / "alert-push.json").write_text(json.dumps({"provider": "telegram", "chat_id": "42"}), encoding="utf-8")
    assert notify.local_notifier(tmp_path, read_credential=lambda t: None) is None
    assert isinstance(notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN), notify.TelegramNotifier)
    assert TOKEN not in (tmp_path / "alert-push.json").read_text(encoding="utf-8")



def test_the_local_telegram_push_says_in_korean_what_to_do(tmp_path, monkeypatch):
    """Owner 2026-11-12 ("이해하기 어려운 것들이 많아"): the phone says what happened, what it means for the site
    and what to do, in plain Korean with no English word, command or reason code."""
    monkeypatch.setattr(notify.os, "name", "posix")
    (tmp_path / "alert-push.json").write_text(json.dumps({"provider": "telegram", "chat_id": "42"}), encoding="utf-8")
    opener = Opener()
    notifier = notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN)
    assert isinstance(notifier, notify.LocalTelegramNotifier)
    notifier._opener = opener
    login = Alert.of("portal", "AUTH_EXPIRED", 900, NOW)
    assert notify.push([login], notifier, notify.PushPolicy(tmp_path / "s.json"), source="local PC", now=NOW) == notify.SENT
    text = json.loads(opener.requests[0]["body"])["text"]
    assert text.startswith("🔴 포털: 로그인이 풀렸어요\n새 꽁밥만 늦어지고, 사이트는 그대로예요.\n"
                           "👉 할 일: 운영 컴퓨터에 원격 접속해 크롬에서 로그인\n\n모르는 건 그냥 물어보세요 · ")
    assert text.endswith(" 운영 컴퓨터") and len(text.splitlines()) == 5
    assert TOKEN not in text and PRIVATE not in text


def test_every_phone_alert_is_plain_korean_with_a_site_line_and_a_to_do():
    import re
    from ggongbab.alerts import REASONS
    for component in notify.PHONE_COMPONENT:
        for reason in REASONS:
            if reason == "OK":
                continue
            alert = Alert.of(component, reason, 900, NOW)
            for button in (False, True):
                text = notify.format_phone([alert], login_button=button, now=NOW)
                assert re.search(r"[A-Za-z_]", text) is None, text
                assert text.startswith(("🔴", "🟡", "🟠")) and "\n👉 할 일: " in text and len(text.splitlines()) == 5
    quiet = notify.format_phone([Alert.of("portal", "SCAN_DELAYED", 900, NOW)], now=NOW)
    assert quiet.startswith("🟡 포털: 조금 늦어지고 있어요") and "👉 할 일: 없어요." in quiet
    unread = notify.format_phone([Alert.of("dooray_radar", "UNREAD_RADAR_DISABLED", 60, NOW)], now=NOW)
    assert unread.startswith("🔴 두레이 메일:") and "「🔓 풀기」" in unread and "읽은 메일은 계속 가져와요" in unread
    fixed = notify.format_phone([Alert.of("portal", "CONTRACT_CHANGED", 900, NOW)], now=NOW)
    assert fixed.startswith("🟠 포털: 화면이 바뀌어 읽지 못해요") and "클로드" in fixed
    back = notify.format_phone([], ["portal"], now=NOW)
    assert back.startswith("✅ 포털: 다시 괜찮아요\n\n")
    assert notify.PHONE_ASK not in back


def test_an_unread_alert_brings_the_unlock_button_for_the_latch_set_now(tmp_path):
    (tmp_path / "alert-push.json").write_text(json.dumps({"provider": "telegram", "chat_id": "42"}), encoding="utf-8")
    alert = Alert.of("dooray_radar", "UNREAD_RADAR_DISABLED", 60, NOW)
    notifier = notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN)
    assert notifier.markup([alert]) is None
    (tmp_path / notify.UNREAD_LATCH).write_text(json.dumps({"reason": "X", "at": 1794447945.82}), encoding="utf-8")
    assert notify.unread_button_id(tmp_path) == "u1794447945"
    notifier._opener = opener = Opener()
    assert notify.push([alert], notifier, notify.PushPolicy(tmp_path / "s.json"), source="local PC", now=NOW) == notify.SENT
    body = json.loads(opener.requests[0]["body"])
    assert body["reply_markup"] == {"inline_keyboard": [[{"text": "🔓 풀기", "callback_data": "agent:ok:u1794447945"}]]}
    assert notifier.markup([crit()]) is None
    (tmp_path / notify.UNREAD_LATCH).write_text("not json", encoding="utf-8")
    assert notify.unread_button_id(tmp_path) is None


def test_a_login_alert_brings_the_login_button_while_easy_login_is_on(tmp_path, monkeypatch):
    """Owner 2026-10-31: "로그인 버튼이 있으면 누를게" - the 🔑 button asks the PC for a new code."""
    monkeypatch.setattr(notify.os, "name", "posix")
    (tmp_path / "alert-push.json").write_text(json.dumps({"provider": "telegram", "chat_id": "42"}), encoding="utf-8")
    (tmp_path / "easy-login.json").write_text(json.dumps({"enabled": True, "expected_id": "x"}), encoding="utf-8")
    sent = []
    for alert in (Alert.of("portal", "AUTH_EXPIRED", 900, NOW), crit()):
        notifier = notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN)
        notifier._opener = opener = Opener()
        assert notify.push([alert], notifier, notify.PushPolicy(tmp_path / f"{len(sent)}.json"), source="local PC",
                           now=NOW) == notify.SENT
        sent.append(json.loads(opener.requests[0]["body"]))
    login, stale = sent
    assert login["reply_markup"] == {"inline_keyboard": [[{"text": "🔑 로그인 요청", "callback_data": "login:go"}]]}
    assert notify.PHONE_LOGIN_TODO in login["text"]
    assert "reply_markup" not in stale and notify.PHONE_LOGIN_TODO not in stale["text"]
    (tmp_path / "easy-login.json").unlink()
    notifier = notify.local_notifier(tmp_path, read_credential=lambda t: TOKEN)
    notifier._opener = opener = Opener()
    notify.push([Alert.of("portal", "AUTH_EXPIRED", 900, NOW)], notifier, notify.PushPolicy(tmp_path / "off.json"),
                source="local PC", now=NOW)
    body = json.loads(opener.requests[0]["body"])
    assert "reply_markup" not in body and notify.PHONE_LOGIN_TODO not in body["text"]


def test_the_phone_waits_out_a_brief_critical_like_the_toast(tmp_path):
    sink = Recorder()
    assert notify.push_local(tmp_path, [crit()], now=NOW, notifier=sink) == notify.NOTHING
    assert notify.push_local(tmp_path, [ok()], now=NOW + 60, notifier=sink) == notify.NOTHING
    notify.push_local(tmp_path, [crit()], now=NOW + 120, notifier=sink)
    assert notify.push_local(tmp_path, [crit()], now=NOW + 120 + notify.TOAST_CRITICAL_AFTER_SECONDS,
                             notifier=sink) == notify.SENT
    assert len(sink.messages) == 1

# --- Windows toast on the operations PC --------------------------------------------------------
class Run:
    def __init__(self, code=0, error=None):
        self.code, self.error, self.commands = code, error, []

    def __call__(self, command, **kwargs):
        self.commands.append((command, kwargs))
        if self.error:
            raise self.error
        return type("Done", (), {"returncode": self.code})()


def test_the_toast_is_fixed_korean_wording_from_fixed_fields():
    title, body = notify.format_toast([Alert.of("portal", "AUTH_EXPIRED", 63564, NOW)])
    assert title == "밥도둑 운영: 조치가 필요합니다"
    assert body.splitlines() == ["Portal 공지 수집 · 로그인 만료",
                                 "운영 Chrome에서 직접 로그인하세요. 로그인 화면이 닫히면 저절로 다시 시작합니다."]
    assert notify.format_toast([], ["dooray_radar"]) == ("밥도둑 운영: 다시 정상입니다", "Dooray 메일 레이더 · 다시 정상")
    for reason in ("AUTH_EXPIRED", "SCAN_STALE", "BROWSER_ABSENT", "CONTRACT_CHANGED", "WORKER_NOT_RUNNING"):
        _, text = notify.format_toast([Alert.of("portal", reason, 900, NOW)])
        assert PRIVATE not in text and "http" not in text


def test_the_toast_runs_hidden_powershell_and_reports_fixed_codes():
    run = Run()
    toast = notify.WindowsToastNotifier(run=run)
    assert toast.send(("밥도둑 운영: 조치가 필요합니다", "Portal 공지 수집 · 로그인 만료")) == notify.SENT
    command, kwargs = run.commands[0]
    assert command[:5] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass"]
    assert command[5] == "-EncodedCommand" and kwargs["timeout"] == 30
    import base64
    import subprocess
    script = base64.b64decode(command[6]).decode("utf-16-le")
    assert "ToastNotificationManager" in script and notify.TOAST_APP_ID in script
    assert "로그인" not in script
    assert kwargs["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)
    assert notify.WindowsToastNotifier(run=Run(code=1)).send(("t", "b")) == notify.TRANSPORT_FAILED
    assert notify.WindowsToastNotifier(run=Run(error=OSError("x"))).send(("t", "b")) == notify.TRANSPORT_FAILED


def test_the_toast_is_on_by_default_on_windows_and_can_be_turned_off(tmp_path):
    assert isinstance(notify.local_toast(tmp_path, windows=True), notify.WindowsToastNotifier)
    assert notify.local_toast(tmp_path, windows=False, linux=False) is None
    (tmp_path / notify.TOAST_CONFIG).write_text(json.dumps({"enabled": False}), encoding="utf-8")
    assert notify.local_toast(tmp_path, windows=True) is None
    assert notify.local_toast(tmp_path, windows=False, linux=True) is None


class DBus:
    """Fake subprocess.run for the Linux notifier: gdbus answers "(uint32 N,)"; every call is kept."""

    def __init__(self, ids=(41, 42, 43), gdbus_code=0, send_code=0, error=None):
        self.calls, self.ids, self.gdbus_code, self.send_code, self.error = [], list(ids), gdbus_code, send_code, error

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        if self.error:
            raise self.error
        if command[0] == "gdbus":
            out = f"(uint32 {self.ids.pop(0)},)\n" if self.gdbus_code == 0 else ""
            return type("Done", (), {"returncode": self.gdbus_code, "stdout": out})()
        return type("Done", (), {"returncode": self.send_code, "stdout": ""})()


def stuck(action="restart_worker", severity="critical", reason="SCAN_STALE"):
    return Alert.of("portal", reason, 900, NOW, severity) if action is None else Alert("portal", severity, reason, 900, NOW, action)


def test_linux_toast_is_in_one_slot_and_replaces_the_previous_one(tmp_path):
    assert isinstance(notify.local_toast(tmp_path, windows=False, linux=True), notify.NotifySendNotifier)
    run = DBus()
    sender = notify.NotifySendNotifier(run=run, state=tmp_path / "toast-id.json", clock=lambda: NOW)
    title, body = sender.render([stuck()], [])
    assert sender.send(sender.render([stuck()], [])) == notify.SENT
    command, kwargs = run.calls[0]
    assert command[:3] == ["gdbus", "call", "--session"] and "org.freedesktop.Notifications.Notify" in command
    assert command[command.index("org.freedesktop.Notifications.Notify") + 1:][:3] == ["밥도둑 운영", "0", ""]
    assert "shell" not in kwargs and kwargs["timeout"] == 15
    assert sender.send(sender.render([], ["portal"])) == notify.SENT
    command, _ = run.calls[1]
    tail = command[command.index("org.freedesktop.Notifications.Notify") + 1:]
    assert tail[:2] == ["밥도둑 운영", "41"]
    assert "'transient': <true>" in tail[-2] and "<byte 1>" in tail[-2] and tail[-1] == "6000"
    assert json.loads((tmp_path / "toast-id.json").read_text(encoding="utf-8"))["id"] == 42


def test_only_an_alert_that_needs_a_person_is_sticky_and_every_toast_says_when(tmp_path):
    run = DBus()
    sender = notify.NotifySendNotifier(run=run, clock=lambda: NOW)
    login = sender.render([stuck("login", reason="AUTH_EXPIRED")], [])
    assert login.sticky and login.level == "critical"
    network = sender.render([stuck("check_network", "warning", "NETWORK_UNSTABLE")], [])
    stale = sender.render([stuck()], [])
    recovered = sender.render([], ["portal"])
    assert not network.sticky and not stale.sticky and recovered.level == "recovered" and not recovered.sticky
    sender.send(login)
    sender.send(stale)
    first, second = (c[0][c[0].index("org.freedesktop.Notifications.Notify") + 1:] for c in run.calls)
    assert "<byte 2>" in first[-2] and first[-1] == "0"
    assert "<byte 1>" in second[-2] and second[-1] == "20000"
    from datetime import datetime
    stamp = datetime.fromtimestamp(NOW, notify.KST).strftime("%H:%M")
    assert first[4].endswith(f"({stamp} 기준)'") and "로그인" in first[3 + 1]


def test_linux_toast_text_is_escaped_for_gvariant_and_stays_fixed_korean(tmp_path):
    assert notify._gv_string("a'b\\c\nd") == "'a\\'b\\\\c\\nd'"
    assert notify._gv_string("x\x00y\x07z") == "'xyz'"
    sender = notify.NotifySendNotifier(run=DBus(), clock=lambda: NOW)
    _, body = sender.render([stuck("login", reason="AUTH_EXPIRED")], [])
    assert "scripts/linux/ops.sh" not in body and "로그인" in body
    _, body = sender.render([stuck()], [])
    assert "scripts/linux/ops.sh start" in body and ".cmd" not in body


def test_linux_toast_falls_back_to_notify_send_and_reports_fixed_codes(tmp_path):
    run = DBus(gdbus_code=1)
    sender = notify.NotifySendNotifier(run=run, clock=lambda: NOW, state=tmp_path / "id.json")
    assert sender.send(sender.render([stuck("login", reason="AUTH_EXPIRED")], [])) == notify.SENT
    command, kwargs = run.calls[-1]
    assert command[0] == "notify-send" and "--urgency=critical" in command and "--expire-time=0" in command
    assert "--" in command and kwargs["timeout"] == 30 and not (tmp_path / "id.json").exists()
    assert sender.send(sender.render([], ["portal"])) == notify.SENT
    assert "--hint=byte:transient:1" in run.calls[-1][0] and "--urgency=normal" in run.calls[-1][0]
    assert notify.NotifySendNotifier(run=DBus(gdbus_code=1, send_code=1)).send(("t", "b")) == notify.TRANSPORT_FAILED
    assert notify.NotifySendNotifier(run=DBus(error=OSError("x"))).send(("t", "b")) == notify.TRANSPORT_FAILED


def test_an_old_or_unreadable_toast_id_is_not_reused(tmp_path):
    state = tmp_path / "id.json"
    run = DBus()
    sender = notify.NotifySendNotifier(run=run, state=state, clock=lambda: NOW)
    state.write_text(json.dumps({"id": 9, "at": NOW - 2 * 86400}), encoding="utf-8")
    sender.send(("t", "b"))
    assert run.calls[0][0][run.calls[0][0].index("org.freedesktop.Notifications.Notify") + 2] == "0"
    state.write_text("not json", encoding="utf-8")
    sender.send(("t", "b"))
    assert run.calls[1][0][run.calls[1][0].index("org.freedesktop.Notifications.Notify") + 2] == "0"


def test_the_toast_waits_out_a_brief_critical_and_keeps_its_own_state(tmp_path):
    """Right after the PC wakes, a scan is late until the workers catch up; that should not pop a
    toast. A critical that lasts 5 minutes does, once, with its own state file."""
    toast = Recorder()
    assert notify.push_local(tmp_path, [crit()], now=NOW, notifier=None, toast=toast) == notify.NOT_CONFIGURED
    assert toast.messages == []
    notify.push_local(tmp_path, [ok()], now=NOW + 60, notifier=None, toast=toast)
    notify.push_local(tmp_path, [crit()], now=NOW + 120, notifier=None, toast=toast)
    notify.push_local(tmp_path, [crit()], now=NOW + 120 + notify.TOAST_CRITICAL_AFTER_SECONDS, notifier=None,
                      toast=toast)
    assert len(toast.messages) == 1 and isinstance(toast.messages[0], str)
    assert (tmp_path / notify.TOAST_STATE).exists() and not (tmp_path / "alert-push-state.json").exists()


def test_the_toast_renders_korean_through_its_own_render_hook(tmp_path):
    run = Run()
    toast = notify.WindowsToastNotifier(run=run)
    policy = notify.PushPolicy(tmp_path / "s.json")
    assert notify.push([Alert.of("portal", "AUTH_EXPIRED", 900, NOW)], toast, policy, source="local PC", now=NOW) == notify.SENT
    import base64
    script = base64.b64decode(run.commands[0][0][6]).decode("utf-16-le")
    encoded = [part.split("'")[0] for part in script.split("FromBase64String('")[1:]]
    title, body = (base64.b64decode(e).decode("utf-8") for e in encoded)
    assert title == "밥도둑 운영: 조치가 필요합니다" and body.startswith("Portal 공지 수집 · 로그인 만료")


# --- cloud monitor ------------------------------------------------------------------------
def iso(seconds_ago):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(NOW - seconds_ago, timezone.utc).isoformat()


def test_cloud_watch_alerts_on_stale_or_expired_collectors_even_with_the_pc_off():
    rows = [{"agent_id": "portal-list-poller", "status": "healthy", "last_success_at": iso(3 * 3600)},
            {"agent_id": "dooray-radar", "status": "auth_required", "last_success_at": iso(60)},
            {"agent_id": "dooray-resident", "status": "healthy", "last_success_at": iso(99 * 3600)}]
    sink, logs = Recorder(), []
    assert cloud_watch.run(rows=rows, outcome="success", notifier=sink, now=NOW, log=logs.append) == notify.SENT
    text = sink.messages[0]
    assert "cloud monitor" in text and "Portal LIST · SCAN_STALE" in text and "Dooray Radar · AUTH_EXPIRED" in text
    assert "dooray-resident" not in text


def test_cloud_watch_reports_a_failed_refresh_and_unreadable_heartbeats():
    sink = Recorder()
    cloud_watch.run(rows=None, outcome="failure", notifier=sink, now=NOW, log=lambda _: None)
    assert "Cloud refresh · REFRESH_FAILED" in sink.messages[0] and "NO_SUCCESS_RECORDED" in sink.messages[0]


def test_cloud_watch_is_quiet_when_healthy_paused_or_unconfigured():
    healthy = [{"agent_id": "portal-list-poller", "status": "healthy", "last_success_at": iso(30)}]
    stale = [{"agent_id": "portal-list-poller", "status": "healthy", "last_success_at": iso(7200)}]
    sink = Recorder()
    assert cloud_watch.run(rows=healthy, outcome="success", notifier=sink, now=NOW, log=lambda _: None) == "WATCH_OK"
    from datetime import datetime
    until = datetime.fromtimestamp(NOW).date().isoformat()
    assert cloud_watch.run(rows=stale, outcome="success", notifier=sink, now=NOW, paused_until=until,
                           log=lambda _: None) == "WATCH_PAUSED"
    assert cloud_watch.run(rows=stale, outcome="success", notifier=None, now=NOW,
                           log=lambda _: None) == notify.NOT_CONFIGURED
    assert sink.messages == []


def test_cloud_notifier_reads_only_the_environment_it_is_given():
    assert cloud_watch.cloud_notifier({}) is None
    assert isinstance(cloud_watch.cloud_notifier({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "1"}),
                      notify.TelegramNotifier)
    assert isinstance(cloud_watch.cloud_notifier({"NTFY_TOKEN": "tk_x", "NTFY_TOPIC": "t"}), notify.NtfyNotifier)


def test_owner_connection_test_uses_only_the_approved_safe_message(tmp_path, monkeypatch):
    import alert_push
    sink = Recorder()
    monkeypatch.setattr(alert_push, "CONFIG", tmp_path / "absent.json")
    monkeypatch.setattr(notify, "local_notifier", lambda _: sink)
    assert alert_push.main(["--test"]) == 0
    assert sink.messages == ["✅ Babdoduk monitoring connected\n\ncomponent: operations\nstatus: healthy"]


def test_cloud_watch_tells_the_owners_telegram_in_plain_korean():
    rows = [{"agent_id": "dooray-radar", "status": "auth_required", "last_success_at": iso(60)}]
    opener = Opener()
    sink = notify.TelegramNotifier(TOKEN, "42", opener=opener)
    assert cloud_watch.run(rows=rows, outcome="success", notifier=sink, now=NOW, log=lambda _: None) == notify.SENT
    text = json.loads(opener.requests[0]["body"])["text"]
    assert text.startswith("🔴 두레이 메일: 로그인이 풀렸어요")
    assert "AUTH_EXPIRED" not in text and text.endswith(" 클라우드 감시")


def test_review_mutes_only_reminders_for_one_incident(tmp_path):
    policy = notify.PushPolicy(tmp_path / 'state.json', remind_seconds=60)
    incident = {"reason": "DOORAY_UNREAD_INVARIANT_BROKEN", "at": NOW - 1}
    notify.atomic_json(tmp_path / notify.UNREAD_LATCH, incident)
    notify.atomic_json(tmp_path / "unread-reviewed.json", dict(incident, reviewed=True))
    alert = Alert.of("dooray_radar", "UNREAD_RADAR_DISABLED", 60, NOW)
    new, _, state = policy.select([alert], NOW)
    assert new == [alert]
    policy.commit(state, notify.SENT, NOW)
    assert not policy.select([alert], NOW + 61)[0]
    assert policy.select([], NOW + 61)[1] == ["dooray_radar"]
    auth = Alert.of("dooray_radar", "AUTH_EXPIRED", 60, NOW)
    assert policy.select([auth], NOW + 1)[0] == [auth]
    notify.atomic_json(tmp_path / notify.UNREAD_LATCH, dict(incident, at=NOW + 2))
    assert policy.select([alert], NOW + 3)[0] == [alert]
    notify.atomic_json(tmp_path / notify.UNREAD_LATCH, dict(incident, reason="DOORAY_UNREAD_RESTORE_FAILED"))
    assert policy.select([alert], NOW + 61)[0] == [alert]


def test_mute_is_bound_to_one_scan_and_does_not_swallow_other_alerts(tmp_path):
    at = NOW - 7200.25
    latch = tmp_path / notify.UNREAD_LATCH
    incident = {"reason": "DOORAY_UNREAD_INVARIANT_BROKEN", "at": at}
    notify.atomic_json(latch, dict(incident, requests=[["GET", "not-for-notification"]]))
    alert = Alert.of("dooray_radar", "UNREAD_RADAR_DISABLED", 60, NOW)
    notifier = notify.LocalTelegramNotifier(TOKEN, "42", local=tmp_path)
    msg = notifier.render([alert], [])
    assert "6시간" in msg and "not-for-notification" not in msg
    rows = notifier.markup([alert])["inline_keyboard"]
    assert rows[0][0]["callback_data"] == f"agent:no:m{at}"
    assert rows[1][0]["callback_data"] == f"agent:ok:u{int(at)}"
    before = latch.read_bytes()
    assert notify.mute_unread(tmp_path, f"m{at}", NOW)
    assert latch.read_bytes() == before
    assert json.loads((tmp_path / notify.UNREAD_MUTE).read_text()) == dict(incident, muted=True)
    policy = notify.PushPolicy(tmp_path / 'state.json')
    first, _, state = policy.select([alert], NOW)
    assert first == [alert]
    policy.commit(state, notify.SENT, NOW)
    later = NOW + 6 * 3600
    assert not policy.select([alert], later)[0]
    for reason in ("AUTH_EXPIRED", "WORKER_NOT_RUNNING"):
        other = Alert.of("dooray_radar", reason, 60, later)
        assert policy.select([other], later)[0] == [other]
    assert policy.select([], later)[1] == ["dooray_radar"]
    notify.atomic_json(latch, dict(incident, at=at + 0.1))
    assert not notify.mute_unread(tmp_path, f"m{at}", later)
    assert policy.select([alert], later)[0] == [alert]
    notify.atomic_json(latch, dict(incident, reason="DOORAY_UNREAD_RESTORE_FAILED"))
    assert len(notifier.markup([alert])["inline_keyboard"]) == 1
    assert not notify.mute_unread(tmp_path, f"m{at}", later)
    notify.atomic_json(latch, incident)
    (tmp_path / notify.UNREAD_MUTE).write_text("broken")
    (tmp_path / 'unread-reviewed.json').write_text("broken")
    assert policy.select([alert], later)[0] == [alert]
