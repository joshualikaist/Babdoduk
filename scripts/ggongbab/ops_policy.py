"""Pure operational policy: fixed reasons, no content or account information."""
from .portal_session import SAFE_REASON_CODES

# Legacy dedicated browsers (`separate` mode, the rollback). The unified Ops Chrome uses
# ops_browser.UNIFIED_PORT; which one a worker attaches to is ops_browser.slot_for().
PORTAL_PORT = 9223
DOORAY_PORT = 9222
WARNING_SECONDS = 180
CRITICAL_SECONDS = 600
MAX_RESTARTS = 5

TRANSIENT = frozenset({
    "WORKER_EXITED", "PORTAL_LIST_CONNECT_TIMEOUT", "PORTAL_LIST_READ_TIMEOUT",
    "PORTAL_LIST_CONNECTION_ERROR", "PORTAL_LIST_TLS_ERROR", "PORTAL_LIST_CHUNK_READ_ERROR",
    "PORTAL_LIST_TRANSPORT_UNAVAILABLE", "PORTAL_HEARTBEAT_WRITE_FAILED",
})
HUMAN = frozenset({
    "PORTAL_LIST_AUTH_REQUIRED", "PORTAL_LIST_REDIRECT_REQUIRES_MANUAL_REVIEW",
    "PORTAL_SESSION_COOKIE_MISSING_OR_AMBIGUOUS", "PORTAL_SESSION_COOKIE_UNUSABLE",
    "PORTAL_CONTEXT_MISSING_OR_AMBIGUOUS", "PORTAL_SESSION_HANDOFF_FAILED",
    "PORTAL_LIST_SESSION_UNAVAILABLE", "PORTAL_UI_CHANGED", "PORTAL_RESIDENT_OWNER_UNVERIFIED",
    "PORTAL_LIST_STATE_UNAVAILABLE", "PORTAL_LIST_SCAN_INCOMPLETE", "OPS_STATE_UNAVAILABLE",
    "OPS_CONFIGURATION_REQUIRED", "OPS_RETRY_EXHAUSTED", "OPS_WORKER_UNRESPONSIVE",
})
REASONS = SAFE_REASON_CODES | TRANSIENT | HUMAN | frozenset({
    "WORKER_STARTING", "WORKER_RUNNING", "WORKER_STOPPED", "WORKER_ALREADY_RUNNING",
    "WATCHDOG_STARTING", "WATCHDOG_ALREADY_RUNNING", "PORTAL_BROWSER_STARTED",
    "PORTAL_BROWSER_RECOVERED", "PORTAL_BROWSER_ABSENT", "OPS_DISABLED",
    "PORTAL_OPERATION_STATUS", "DOORAY_RUN_OK", "DOORAY_RUN_FAILED", "PORTAL_LIST_SESSION_REBUILT",
    # Dooray Radar (scripts/ggongbab/dooray_radar.py)
    "DOORAY_RADAR_RUNNING", "DOORAY_RADAR_STOPPED", "DOORAY_AUTH_REQUIRED", "DOORAY_CONTRACT_CHANGED",
    "DOORAY_BROWSER_ABSENT", "DOORAY_UNREAD_INVARIANT_BROKEN", "DOORAY_TRANSPORT_FAILED", "DOORAY_WRITE_FAILED",
    "DOORAY_CONFIGURATION_REQUIRED", "DOORAY_BROWSER_UNVERIFIED",
    # Unified Ops Chrome (scripts/ggongbab/ops_browser.py)
    "OPS_BROWSER_TAB_OPENED", "OPS_BROWSER_TAB_OPEN_FAILED", "OPS_BROWSER_TARGETS_UNAVAILABLE",
    "OPS_BROWSER_START_BUSY", "OPS_BROWSER_MODE_CHANGED", "OPS_WORKERS_STILL_RUNNING",
    "OPS_BROWSER_UNVERIFIED", "OPS_BROWSER_STALE", "OPS_BROWSER_CHANGED", "OPS_BROWSER_CLOSE_FAILED",
    "OPS_PROOF_JOB_TIMEOUT", "OPS_BROWSER_TAB_UNRESPONSIVE", "OPS_BROWSER_TAB_RESTORED",
    "OPS_BROWSER_CDP_ERROR", "OPS_AUTO_RESUMED", "OPS_BROWSER_AUTO_OPENED", "OPS_BROWSER_AUTO_OPEN_FAILED",
    # Easy Login assist (scripts/ggongbab/easy_login.py, docs/PORTAL_EASY_LOGIN_ASSIST.md)
    "EASY_LOGIN_STARTED", "EASY_LOGIN_CODE_SENT", "EASY_LOGIN_DISABLED", "EASY_LOGIN_NO_PUSH",
    "EASY_LOGIN_RATE_LIMITED", "EASY_LOGIN_PAUSED_UNANSWERED", "EASY_LOGIN_NO_LOGIN_PAGE",
    "EASY_LOGIN_MFA_ALREADY_OPEN", "EASY_LOGIN_BUSY", "EASY_LOGIN_BROWSER_UNAVAILABLE", "EASY_LOGIN_PUSH_FAILED",
    "EASY_LOGIN_STOPPED_UNEXPECTED_PAGE", "EASY_LOGIN_STOPPED_NOT_EASY_LOGIN", "EASY_LOGIN_STOPPED_ID_EMPTY",
    "EASY_LOGIN_STOPPED_ID_MISMATCH", "EASY_LOGIN_STOPPED_SSO_ERROR", "EASY_LOGIN_STOPPED_CAPTCHA",
    "EASY_LOGIN_STOPPED_UNRESPONSIVE", "EASY_LOGIN_STOPPED_NO_PROGRESS",
    # ... on the owner's request from Telegram (easy_login.run_assist(requested=True))
    "EASY_LOGIN_REQUESTED", "EASY_LOGIN_REQUEST_NOT_STARTED", "EASY_LOGIN_REQUEST_TOO_SOON",
    "EASY_LOGIN_REQUEST_DAILY_MAX", "EASY_LOGIN_NOT_NEEDED", "EASY_LOGIN_STOPPED_TABS_UNCLEAR", "EASY_LOGIN_QUIET_HOURS",
    "EASY_LOGIN_MAIL_BACK",
    # Session refresh: the Portal's own refresh button and a reload of the Dooray tab every two hours
    # (scripts/ggongbab/session_refresh.py, docs/SESSION_REFRESH.md)
    "SESSION_REFRESH_PORTAL_RELOADED", "SESSION_REFRESH_PORTAL_NO_TAB",
    "SESSION_REFRESH_PORTAL_LOGGED_OUT", "SESSION_REFRESH_PORTAL_SESSION_ENDED", "SESSION_REFRESH_MAIL_RELOADED",
    "SESSION_REFRESH_MAIL_NO_TAB", "SESSION_REFRESH_MAIL_LOGGED_OUT", "SESSION_REFRESH_MAIL_SESSION_ENDED",
    "SESSION_REFRESH_TOO_SOON", "SESSION_REFRESH_BUSY", "SESSION_REFRESH_BROWSER_UNAVAILABLE",
    "SESSION_REFRESH_OPS_DISABLED", "SESSION_REFRESH_MAIL_BUSY", "DOORAY_RECHECK_BUSY",
    # Instagram radar (scripts/ggongbab/instagram/, docs/INSTAGRAM_RADAR.md)
    "IG_RADAR_RUNNING", "IG_RADAR_CYCLE_OK", "IG_RADAR_CYCLE_FAILED", "IG_TOKEN_INVALID", "IG_SCOPE_MISSING",
    "IG_RATE_LIMITED", "IG_SLOWED_DOWN", "IG_ACCOUNT_UNSUPPORTED", "IG_ACCOUNT_ERROR", "IG_MODEL_UNAVAILABLE",
    "IG_OPENAI_ERRORS", "IG_TELEGRAM_FAILED", "IG_DOORAY_FAILED", "IG_DOORAY_UNVERIFIED", "IG_INGEST_CHECK_FAILED",
    # Reader tips, reviewed through the Instagram radar's bot (scripts/ggongbab/tips.py, docs/GGONGBAB_TIPS.md)
    "TIP_REVIEW_NOT_READY", "TIP_REVIEW_FAILED", "TIP_DOORAY_FAILED", "TIP_CLASSIFY_FAILED", "TIP_EMPTY_DROPPED", "TIP_QR_LINK",
    # Held free-food events asked on the same bot (scripts/ggongbab/held.py, docs/GGONGBAB_TRIGGER.md)
    "HELD_EVENTS_ASKED", "HELD_EVENT_PUBLISHED", "HELD_EVENT_REJECTED", "HELD_CHECK_FAILED",
    # The owner's Telegram messages answered on the ops PC (scripts/ggongbab/ops_agent.py, docs/OPS_AGENT.md)
    "OPS_AGENT_ANSWERED", "OPS_AGENT_FAILED", "OPS_AGENT_LIMIT", "OPS_AGENT_RESTART", "OPS_AGENT_RECHECK",
    "OPS_AGENT_UNREAD_ALLOWED", "OPS_AGENT_TELEGRAM_FAILED", "OPS_AGENT_PANEL_ASKED",
    "OPS_AGENT_PANEL_CHOSEN", "OPS_AGENT_PANEL_FAILED",
})
# The latches a person clears by logging in again in the dedicated browser. The watchdog resumes
# on its own once it sees that login finish (resident_ops.Watchdog.login_completed); the others
# (contract, owner, state, budget) still need an operator's start after review.
LOGIN = frozenset({
    "PORTAL_LIST_AUTH_REQUIRED", "PORTAL_LIST_REDIRECT_REQUIRES_MANUAL_REVIEW",
    "PORTAL_SESSION_COOKIE_MISSING_OR_AMBIGUOUS", "PORTAL_SESSION_COOKIE_UNUSABLE",
    "PORTAL_CONTEXT_MISSING_OR_AMBIGUOUS", "PORTAL_SESSION_HANDOFF_FAILED",
})


def reason(value):
    return value if isinstance(value, str) and value in REASONS else "WORKER_EXITED"


def restart_action(code, attempts, browser_recoveries=0):
    code = reason(code)
    if code in HUMAN:
        return "manual", None
    if attempts >= MAX_RESTARTS:
        return "exhausted", None
    delay = min(60 * 2 ** attempts, 900)
    if code == "PORTAL_CDP_ATTACH_TIMEOUT":
        return ("recover", delay) if browser_recoveries < 1 else ("manual", None)
    if code in TRANSIENT:
        return "retry", delay
    return "manual", None


def alert_state(code, last_success, now):
    """Future notifier interface: stable enums + numeric age, never user content."""
    code = reason(code)
    age = max(0, int(now - last_success)) if last_success is not None else None
    if code in HUMAN or code == "PORTAL_CDP_ATTACH_TIMEOUT":
        severity, action = "critical", "operator_required"
    elif age is None or age > CRITICAL_SECONDS:
        severity, action = "critical", "collector_offline"
    elif age > WARNING_SECONDS or code in TRANSIENT or code == "PORTAL_BROWSER_ABSENT":
        severity, action = "warning", "collector_delayed"
    else:
        severity, action = "healthy", "none"
    return {"component": "portal", "severity": severity, "action": action,
            "reason": code, "last_success_age_seconds": age}
