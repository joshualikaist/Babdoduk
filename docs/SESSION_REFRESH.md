# Session refresh (owner request 2026-11-30)

The Portal's session ended about **4 h 26 min after every login** (11 logins, 2026-11-18..30, always the same
length, however busy the worker was), and the owner cannot approve a new login by phone while asleep
(about 03:00-10:00). The owner's remedy: "press the refresh button yourself every two hours". This does that, on
tabs that are already logged in, and measures whether it helps.

## What it does

`scripts/ggongbab/session_refresh.py`, started every two hours by a user timer (action `session-refresh` of
`scripts/windows/ggongbab_workers.py`). In the Ops Chrome, over the loopback CDP client of the other ops tools:

1. **Portal:** reloads the Portal tab as it is (`Page.reload`), the browser's own refresh button (F5), which is the
   refresh the owner meant (2026-12-01). The first version (2026-11-30) pressed the to-do widget's `fn_refresh()`
   instead; that did not help: the session still ended at 18:09, 4 h 26 min after the 13:42 login. Nothing in the
   page is clicked and no script is run in it.
2. **Dooray:** reloads the mail tab as it is (`Page.reload`, no address of its own), the same operation the
   workers already use to restore a discarded tab. Dooray's inbox has no labelled refresh control (generated class
   names), so nothing in it is clicked.

It never types, never navigates, never opens or closes a tab, never reads or stores a cookie, token, password or page
text, and never touches a login or verification page: a Portal or SSO tab on a login page, or Dooray's account-type
page, is reported as `..._LOGGED_OUT` and left to the Easy Login assist and the owner. It does not approve, extend
or answer anything of the MFA (docs/PORTAL_EASY_LOGIN_ASSIST.md stays as it is, including its quiet hours).

## Limits and safety

* The timer fires at 00:07, 02:07, ... 22:07 Seoul time, around the clock. A run within 100 minutes of the last one
  that touched a tab, or a fifteenth in 24 hours, does nothing (`SESSION_REFRESH_TOO_SOON`).
* It takes the Easy Login lock, so it never runs during a login attempt (`SESSION_REFRESH_BUSY`). It does nothing while
  the ops are switched off (`ops-control.json`, `SESSION_REFRESH_OPS_DISABLED`).
* A one-off Dooray recheck and the timer share the OS lock on `.local/dooray-recheck-refresh.lock`.
  When a recheck owns it, the timer skips only the mail tab (`SESSION_REFRESH_MAIL_BUSY`). The Portal
  can still refresh. A skipped mail-only run does not use the refresh budget. When the timer owns it,
  the recheck waits up to 45 seconds and exits unsuccessfully if still busy (`DOORAY_RECHECK_BUSY`).
  The timer checks that the original mail tab still qualifies and holds the lock through the 20-second
  settle even if the reload reply times out. The recheck acquires it before attaching and releases it
  after disconnecting. Ordinary background scans keep their existing schedule. This never clears the
  unread safety latch or exempts any browser requests from the guard.
* Fixed reason codes only, in `.local/ops-session-refresh.log` (`SESSION_REFRESH_PORTAL_RELOADED`,
  `..._PORTAL_NO_TAB`, `..._PORTAL_LOGGED_OUT`, `..._PORTAL_SESSION_ENDED`, `..._MAIL_RELOADED`, `..._MAIL_NO_TAB`,
  `..._MAIL_LOGGED_OUT`, `..._MAIL_SESSION_ENDED`, `..._BROWSER_UNAVAILABLE`). The state file
  `.local/session-refresh-state.json` holds timestamps, those codes and `minutes_since_login` only.

## Install (ops PC)

```
cp scripts/linux/babdoduk-session-refresh.service scripts/linux/babdoduk-session-refresh.timer ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now babdoduk-session-refresh.timer
systemctl --user start babdoduk-session-refresh.service      # one run now; needs ~/Babdoduk-ops on this code
```

Remove with `systemctl --user disable --now babdoduk-session-refresh.timer`.

## Does it work? Read it, do not assume it

Whether a button press lengthens the session is not known from the code: the Portal's LIST polling with the same
login never did. Every run keeps the minutes since the last login (`ops-control.json` `resume`). The check:

* Without refresh, `PORTAL_LIST_AUTH_REQUIRED` follows a login by 4 h 26 min (`.local/ops-portal.log`, after the
  `OPS_AUTO_RESUMED` line of the login).
* **First test, 2026-11-30:** login 13:42:43, so without refresh the session would end at about 18:08. The first
  press was made by hand at 14:03 (20 minutes into the session), then every two hours. A session still alive well
  after 18:08, and through the next night, means the refresh works. A `PORTAL_LIST_AUTH_REQUIRED` at about 18:08
  means it does not: remove the timer and tell the owner.
