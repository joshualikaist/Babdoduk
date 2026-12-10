# Babdoduk product requirements

Status: lab design baseline, 2026-09-23. Product choices marked **Open** require the owner's decision before changing their data or meaning. This document describes intended user behavior; `ARCHITECTURE.md` records implementation and safety boundaries.

## Product definition and vision

Babdoduk helps people at KAIST check food opportunities, choose a meal, and explore food culture and campus experiences. A successful visit may end after a single cafeteria lookup. The service should make that short task easy while giving interested visitors a path into Babdoduk's editorial voice and activities.

The current product started as a personal food and social hub. The recurring campus task is now important enough to lead the navigation and home page. KAIST remains the primary context; dish ideas and editorial content need not be restricted to food sold on campus.

## Problem and principles

Visitors currently need to discover the food tools through navigation, and “오늘 뭐 먹지?” refers both to available food and to a dish recommendation embedded in the magazine. The two questions are different:

- **What is available?** A dated KAIST menu or a publishable free-food event. This is information, subject to source freshness and participation conditions.
- **What should I choose?** One drawn idea: a cafeteria meal serving now, a campus restaurant menu transcribed from a photographed menu, or a popular delivery dish from the local food catalog. Restaurant and delivery picks are suggestions, not confirmation that a venue sells them today.

Principles: solve the meal task before decoration; distinguish facts, suggestions and unknowns; show one clear next action; keep editorial curiosity without turning every article into promotion; use playfulness only where it helps choosing; keep public data within approved publication boundaries.

## Target users and needs

These are hypotheses from the current features, not measured audience segments.

| User | Immediate question | Most useful task | Likely entry and next step |
| --- | --- | --- | --- |
| KAIST student near a meal | What is served now? | Check dated menu by restaurant and meal | Home or direct link → cafeteria menu |
| Student looking for free food | Is a relevant event upcoming? | Check time, place, eligibility and registration | Ggongbab → event's approved public action |
| Undecided eater | What dish should I pick? | Get a reasoned suggestion and alternatives | Home or picker link → choose or try again |
| Food-content visitor | What can I learn or watch? | Browse four magazine desks and source links | Search/SNS → magazine → original item |
| Interested participant | What is happening with Babdoduk? | Check confirmed event state and instructions | Home/SNS → events → participation details |
| Returning recorder | What did I eat or spend? | Review and edit local entries | Food log → record/history |

## Pillars and feature hierarchy

| Tier | Experience | Present implementation |
| --- | --- | --- |
| Core | **Check today's food**: KAIST cafeteria, publishable upcoming free food | `ggongbab.html`, `js/ggongbab.js`, `js/kaist-menu.js` |
| Core | **Choose a dish** (오늘 뭐 먹지): one button draws a KAIST cafeteria meal, a campus restaurant menu or a nearby restaurant dish with its listed price and map link | `choose.html` with `js/pick.js`, `js/food-engine.js` and the public menu snapshot (docs/PICK.md) |
| Secondary | Explore: the source-backed magazine, curated restaurant map, history and social channels | `mukbang.html` (`docs/MAGAZINE_DISCOVERY.md`), `history.html`, external links |
| Secondary | Participate: verified events and collaborations | `event.html` |
| Unreleased (lab only) | Food expense and meal log: personal, creator-authored or explicitly separated modes; owner decision open | `food.html` (noindex, nofollow; linked only from `lab.html`), `data/food-log.json`, browser localStorage |
| Experimental | Isolated layout, fixture and preview work | `lab.html`, `lab-ggongbab.html` |
| Operational | Collection, validation, publication, session recovery and monitoring | `scripts/`, `supabase/`, workflows; never a public navigation destination |

The capsule machine's animation only presents the drawn result; it is not an availability source or a separate product pillar.

## Primary journeys

1. **Check**: Home or direct visit → today's food → cafeteria or free food → date, location and conditions → approved next action or finish.
2. **Choose**: Home or direct visit → 오늘 뭐 먹지 → one button → one dish or cafeteria meal → draw again or finish (no inputs, owner 2026-11-05).
3. **Explore and participate**: An optional continuation from either journey to a related article, map or confirmed event. Do not require this continuation for task success.

The home page should show the service definition, primary check action, secondary choose action, a small freshness-aware summary when available, then confirmed activity and editorial content. Do not make unfinished social channels compete with the two primary actions.

## Page responsibilities and naming

| Page | Primary job | Next connection | Exclude |
| --- | --- | --- | --- |
| `index.html` | Orient and start the two core tasks | Today's food, picker, then editorial/events | Equal-weight directory of all features |
| `ggongbab.html` | Answer what is available through free-food and cafeteria tabs | Approved registration or the dish picker | Treat catalog suggestions as live inventory |
| `mukbang.html` | Publish four source-backed lanes (tips, trends, health, habits) with the dated cafeteria summary; a card at `#what` points to 오늘 뭐 먹지 | Original story; the hub for every cafeteria | Fabricated or unsourced stories |
| `choose.html` | 오늘 뭐 먹지: the one dish picker, a direct navigation destination (owner 2026-11-04) | Today's cafeteria meal or a dish with a restaurant, a listed price and a map link | Treating catalog suggestions as live inventory; a second picker |
| `food.html` | Unreleased, lab only: record/review food and expenses once ownership is decided | `lab.html` | Any public navigation link; unlabelled mixture of personal and creator records |
| `event.html` | Show now, coming up and past activity with verified status | Confirmed participation instructions | Past dates described as upcoming |
| `history.html` | Explain Babdoduk's story and provenance | Relevant content and activities | Duplicate the live food dashboard |
| `worldcup.html` | A light activity: pick a favorite dish from a 32-dish bracket drawn from a pool of more than 700 dishes (at most five variants of the same dish), with pick effects, round banners, confetti and a saveable result image (owner P4, 2026-10-13) | Catalog dish names and flavours; results kept in the visitor's browser | Prizes or rankings nobody announced; treating catalog dishes as what a shop sells |
| `tip.html` | Free-food tip board: a visitor reports a free-food event the radar missed (public since 2026-11-02, noindex; docs/GGONGBAB_TIPS.md) | — | Showing a tip the owner has not confirmed |
| `my.html` | 마이 밥도둑: optional sign-in, saved events, calendar and alerts (production since 2026-11-11; docs/MY_BABDODUK.md) | — | Requiring sign-in for any feature |
| `privacy.html` | Privacy policy, served on every host (2026-11-08) | — | Claims the code does not keep |
| `bobyak.html`, `cardnews.html` | Lab only: 밥약 메이커 (docs/BOBYAK.md) and the weekly card news preview (docs/CARDNEWS.md) | — | Served off babdoduk-lab (`vercel.json` answers 404 elsewhere) |
| `lab.html`, `lab-ggongbab.html` | Isolated experiments and tests | Development documentation | Public core navigation or private preview exposure; served on babdoduk-lab only (`vercel.json` answers 404 elsewhere) |

Navigation labels are **오늘의 꽁밥** for the availability hub (owner decision, 2026-09-24; it replaced the earlier proposal 오늘의 한 끼) and **오늘 뭐 먹지** for the one picker, a direct destination since 2026-11-04 (owner: "밥도둑 매거진을 더보기로 넣고, 오늘 뭐 먹지를 위로"); **밥도둑 매거진** moved into the More menu. The home call to action reads **메뉴 뽑기** and points to `choose.html`. The events page is framed as **밥도둑 소식**: notices and upcoming activities first, the past record below. Since 2026-10-13 (owner decision) **소식·이벤트** is a direct top-bar destination beside the two above; the More menu holds 밥도둑 매거진, history, the tip board and the map, and Instagram is a logo beside the wordmark (2026-11-05). “오늘 뭐 먹지?” may remain as supporting copy. Existing URLs keep resolving: `mukbang.html#what` sends the visitor to `choose.html`.

## Functional requirements

- **Owner decision, 2026-09-30 (lab only):** the KAIST food hub adds campus food news after free opportunities, with existing navigation and two tabs. Openings/service changes need no giveaway and never inflate free metrics or archive. News with a source-backed giveaway can coexist with a separately validated free event. See `docs/CAMPUS_FOOD_NEWS.md`.

- Free-food publication requires explicit `food.provided == "true"`, approved/published state, `needs_review == false`, confidence and date/horizon checks. The UI must hide ended events, preserve ascending date order, filters, Radar and featured next event. Initial period is **전체 예정**; a previously saved filter takes precedence. Unknown food is not a negative or a positive assertion.
- Cafeteria menus must carry their actual date/source. A stale payload must not be presented as today's confirmed menu. Restaurant, meal, favourites and retry behavior should be consistent wherever the menu appears.
- Dish recommendations must identify the result as a suggestion (a cafeteria meal with its place and time, or a catalog dish), and never claim live availability, validated health/allergen safety or a measured probability. A draw does not prove the user ate the dish.
- Magazine stories are source-backed only: a real source, URL and title, and a short excerpt of retrieved source text. There is no authored fallback (no Babdoduk Desk). A lane may be sparse or empty. The trend lane shows only recent items with recorded evidence that something is actually happening (demand figures, stockouts, strong engagement, independent reporting), never a product launch, a round-up of launches or a recipe on its own; tips must teach, health needs the source's own health framing, habit excludes celebrity diet stories and company promotion; the habit lane shows dated behavior reporting or research from credible sources; ranking weighs Korean/KAIST audience relevance; the hero is labelled 오늘의 추천 글 unless it is a qualified trend. A story runs once. The daily JSON is publication output; the research layer (registry, candidates, health) is separate (`docs/MAGAZINE_DISCOVERY.md`). Each category remains a vertical reading flow.
- Events must be classified as NOW / COMING UP / PAST by dates and separately report whether occurrence was confirmed, tentative, cancelled or unknown. Past dates do not prove an event happened. Collaborations appear only when supported by authored facts. Existing four detail fields and index/date contract remain until an approved replacement.
- The food log must explain whether an entry is personal, creator-authored or both before changing storage or merging behavior. Existing local entries must remain readable through any later redesign.

## UX, responsive, accessibility and content

The mobile first screen must expose the primary task and a second clear path to choosing. Controls must be usable with keyboard and touch, announce state changes meaningfully, retain visible focus, support text enlargement and Korean/English titles, and respect reduced motion. Test desktop, tablet, 390 px and 360 px mobile layouts, including Windows classic scrollbars and long words.

Use a distinct state for loading, no results, outdated data, failed refresh, and unavailable service. Show a date or last-known status where recency affects the user's decision. Source and confirmation status are content, not decorative badges. Don't invent events, collaborators, restaurant inventory, news, legal pages or user activity to fill an empty state.

## Success measures and open evidence

Before assigning targets, establish a privacy-reviewed baseline. Candidate measures: task completion for finding a dated menu or eligible event; time to first relevant result; picker completion and alternative selection; stale-information misunderstanding in user tests; return visits to the two core tools. Views of an article, button presses and “이거 먹을래” are not evidence of a consumed meal. Do not install analytics as an incidental UI change.

Open owner decisions: positioning of the creator brand relative to the campus utility; final navigation labels; ownership/mode of the food log; verified outcomes of old events; bilingual parity; publication status of legal links; permitted measurement beyond the anonymous hourly visit totals the owner approved on 2026-11-20 (`docs/USAGE_STATS.md`); later production promotion scope. The privacy policy itself shipped as `privacy.html` on 2026-11-08.

## Out of scope and future possibilities

This product definition does not authorize credential or MFA automation, Portal detail GET, new Supabase tables, migrations, account profiles, push notifications, a framework migration or a new backend. Some of these have since shipped under their own owner-authorized tasks: optional accounts (`docs/MY_BABDODUK.md`), push alerts (`docs/PUSH_ALERTS.md`), the calendar subscription and visit counts as Vercel functions (`api/`, `docs/CALENDAR_FEED.md`, `docs/USAGE_STATS.md`) and their migrations (`supabase/migrations/`); this document still does not authorize more. After the core journeys work, investigate optional editorial links and local-only personalization using measured user need and explicit privacy decisions.
