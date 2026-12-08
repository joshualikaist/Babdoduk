# Home free-food calendar

Owner decisions, 2026-10-01: the home answers one question first, "what free food is on today
or soon?". The Phase 1 layout (variant A) and the Phase 2 visual spec are approved, and the calendar is on
main. It replaced the old dated status strip and the shelf's TODAY tile.

## What it shows

One surface (`section#homeCal`), right below the hero copy:

* **Answer line** (today's status only):
  `오늘 2개 · 12:00부터` · `오늘은 없어요 · 다음 10월 7일 (수)` ·
  `오늘 일정은 끝났어요 · 다음 …` · `오늘 일정은 끝났어요` · `예정된 꽁밥이 없어요`.
* **One-line row under the answer (phones only)**: when today has no free food, time, dish and title of the next
  day's first one (panel review 2026-11-28). Tapping it opens that event. It is not shown for today's own events:
  the 2026-11-30 version did, and the 2026-12-09 review found it repeated the list under the month (the owner:
  students check the 오늘의 꽁밥 page, not the home). It steps aside (`fitSoon`) on a screen too short to
  keep the month grid inside the first screen, which stays the checked rule.
* **Month grid**: seven columns, Sunday first (일 월 화 수 목 금 토; EN Sun … Sat), as on a
  wall calendar (owner decision, 2026-10-01). The cafeteria week and the hub's "이번 주" keep their
  own Monday–Sunday logic. 4–6 rows; other-month days are muted.
* **Selected day**: that date's events, one row each, as the hub's (2026-11-05, owner "시간 | 행사 /
  세부내용(작은 글씨, 연하게)", the food in bold): the time in its own column (`종료` under it once over), the
  dish in bold (`BabdodukFreeFood.dishLabel`, words only; a giveaway-only row reads `🎁 경품`, a
  deadline-only one its deadline), then one small muted line of title · place · session · 🎁 경품 · 신청 필요 (the same words as the free-food list; 2026-11-30, the panel found three names for one mark).
  A transparent button covers the row and is named by the title.
  From four listings on (2026-11-05, owner "4개 이상부터는 스크롤바 설치해줘"), the list scrolls inside a
  box as tall as three closed rows plus 40 px of the fourth, so more below shows (`SCROLL_FROM`,
  `fitScroll` in `js/home-calendar.js`, measured again on resize).
  A row opens inline (one at a time) for the full time and place, eligibility, the sign-up deadline,
  the sign-up link and a public original post. There is no modal.
* **다가오는 꽁밥**: up to four upcoming free-food events (time, dish, title) on dates after the selected day (or after today
  when a past day is selected). Hidden when there are none, never an empty heading. A giveaway-only
  listing is not one of them; its date carries the 🎁 marker instead.
  The dish and the title are separated by a dot, and the name may take two lines before it is cut
  (panel 2026-12-09: one line cut long event names).
* **Footer**: `전체 일정 →` (the hub, `ggongbab.html#free`) and `마지막 변경 {time}` (the feed's
  `generatedAt`: an export that changes nothing is not committed, so it is the last change).

On phones the order is copy (with the "꽁밥 지도" button that opens the campus map in a dialog),
calendar, cafeteria line. On wide screens the 3D campus map stays beside the copy on the paper band
(`docs/CAMPUS_MAP.md`; it replaced the photo collage on 2026-11-04) and the calendar splits into the
day (left) and the month (right, 336 px).

## Data and rules

* **Sources**: the same static files as the hub, `data/ggongbab/latest.json` and
  `data/ggongbab/archive/index.json` (a 404 means nothing has been archived yet). No database and no
  Realtime client. Nothing else enters the grid: no cafeteria menus, stories, Babdoduk events or
  campus news.
* **Eligibility and time**: `js/ggongbab-select.js` (`isPublic`, `isUpcoming`, `eventEnd`), so the
  listing rule (explicit food, or a giveaway) and the 3-hour open-ended window are the hub's. A row is
  upcoming while it has not ended, and past afterwards; a deadline-only giveaway ends at its sign-up
  deadline. Rows are keyed by `id` and the live copy wins over an archived one.
* **Giveaways** (owner decision 2026-10-14): a listing with `giveaway` and no explicit food is shown
  but never counted as free food. It adds no dot, no count to the answer line or a cell's `꽁밥 N개`,
  is never the default date and never a 다가오는 꽁밥 row. Its date gets one 🎁 in the cell's upper
  right (muted when every such listing that day has ended), outside the reserved dot slot, and the
  cell's label adds `경품 N개`. Its row names no dish: its bold line is `🎁 경품`, its details add
  `경품 · {description}`, and a deadline-only giveaway (`startAt` equals `registration.deadline`) reads
  `신청 마감 23:59` as its bold line, with no time. A row with food and a gift is free food: its dish leads,
  and `🎁 경품` is on its muted line.
* **Multi-day events** (2026-10-18): an event with `sessions` is one row per session day
  (`BabdodukFreeFood.occurrences`: id `<id>#<n>`, that session's start, end, place and food, every
  other field of the event). Each day gets its own dot, its row in the day panel, its place in
  다가오는 꽁밥 and its own end ("종료" when that day is over), and the row's first line ends with
  `{n}/{total}회차` (EN `Session n/total`). Sessions that do not hold together (fewer than 2 or more than 14,
  out of order, bad times) leave the event as one row, as before. The hub uses the same expansion.
* **Audience** (2026-10-18): an event with `audience` shows `대상 · {text}` in small text on its collapsed
  row, and in its details; an inferred one reads `{text} (추정)`, because a guess from the content is not
  a statement. A plain `eligibility` stays in the details only (and is the details' fallback).
* **KST**: dates are computed from `toKst`/`ymd` and whole-day arithmetic in UTC, so the browser's
  time zone never changes "today".
* **Retained window**: the archive's `windowDays` (30) before today. Older days are inert (not
  focusable, no marker) and the month arrows stop there. Forward browsing reaches two months past
  today's month, or further if a published event is later.
* **Default selection**: today when it has an event that has not ended; otherwise the next date that
  has one (the answer line still speaks about today); otherwise today. The grid always opens on
  today's month. `오늘` (shown only on another month) returns there with the same rule. Coming back to
  the tab after midnight (KST) starts again from the new today; there are no timers.
* **Markers**: an upcoming event is a filled accent dot, a past one a hollow muted ring; at most two
  per day, never a count, title or icon. The marker slot is always reserved. The 🎁 of a giveaway-only
  listing is the one exception to "no icon" and sits outside that slot (see Giveaways).
* **Links**: a sign-up link while the event is open (not ended, deadline not passed); an original
  post only for public web sources (`kaist_public`, `manual`), else an Instagram post's canonical
  permalink (`인스타그램 원문 보기`, 2026-10-31). Mail, reader tips and other internal sources are
  named in plain text (`출처 · KAIST 메일`, `출처 · 제보`). Mail-system hosts are never linked.
* **Loading and errors**: the grid renders at once; dots appear when data arrives. If the live
  snapshot fails the module says `꽁밥 일정을 불러오지 못했어요` and links to the hub; it never shows an
  empty-day message for data it could not read. If only the archive fails, past days say
  `지난 기록을 불러오지 못했어요` instead of `기록 없음`.

## Look

A pocket calendar on the warm home canvas: one `--color-surface` panel with a hairline border and
`--radius-lg`, no shadow, no inner cards, no cell borders. Today is an accent ring with an accent
numeral, the selected date an ink disc (`--color-ink`), today and selected together an accent disc.
The only colour is `--color-accent`. Type is the site's Noto Sans KR at 500/700/800 (no 900).
Motion is limited to 140 ms colour changes and is removed under `prefers-reduced-motion`.

## Accessibility

APG date-grid pattern: `table role="grid"` labelled by the month; focusable `gridcell`s with a
roving tabindex, `aria-selected`, `aria-current="date"` and a full-date label that includes the event
count. Arrow keys move by day and week, Home/End to the row's Sunday/Saturday, PageUp/PageDown by month,
Enter/Space select. A polite live region announces the selected day. Event rows are buttons with
`aria-expanded`/`aria-controls`. Presence is never colour alone (shape and label), forced-colors
keeps today, the selection and the markers, and phone cells are 44 px or wider at 390 px.

## FIRST_COME_PUBLIC_CONTRACT_PENDING

The pipeline records a first-come supply limit internally (`supply_limited`, `supply_limit_text`,
`end_condition` in `scripts/ggongbab/models.py`; `rule_parser.supply_limit`), but the public event
schema (`GG_EVENT_SCHEMA` in `scripts/validate_content.py`) does not export it. The calendar therefore
shows no `선착순` marker and never derives one from titles, summaries or food text.

The owner has agreed that the public contract may later expose the verified fields. That is a
separate, protected change: the exporter, `GG_EVENT_SCHEMA`, the privacy tests and the feed docs.
Once exported, the row's metadata line shows `선착순`, or `선착순 100명` only when the count is in the
data; a structured count would let English say "First 100" without parsing Korean text.

## Tests

`tests/test_home_calendar.py` (month math, KST, states, markers, default selection, disclosure,
errors, keyboard, strings and layout) and the home checks in `scripts/check_site_ui.py`
(`home_summary`, `home_first_screen`, `structure_and_failures`).
