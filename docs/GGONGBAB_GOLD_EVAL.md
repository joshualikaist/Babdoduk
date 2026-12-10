# Offline food-evidence regression set (2026-12-11)

Owner continuation request: expand the 34-example gold seed toward 200 examples, find reproducible
misses and false food claims, and fix them. This task starts from lab `5f6ee738`. It makes no paid
model calls and uses no live account, collector, database or private message as a fixture.

## Inputs and expectations

`tests/fixtures/ggongbab/gold/seed-v0.jsonl` retains all 34 historical gold examples.
`edge-v1.jsonl` adds 166 hand-labelled synthetic examples. The evaluator also loads the existing
MISS-001 registry entry: **200 gold examples plus one historical miss = 201 evaluated samples**.
The new rows have `provenance: synthetic`, a category, a fixed received timestamp and explicit
expected results. Labels were written before running the parser; they are not generated from its output.
No email addresses, URLs, private identifiers or source messages are included in the added file.

| New category | Examples | What it checks |
| --- | ---: | --- |
| Provision | 40 | Korean/English meals, lunchboxes, snacks, refreshments, drinks and coupons |
| Negative | 40 | Non-provision, uncertain provision, paid food and food-related lecture materials |
| Mixed | 24 | A denied meal alongside a genuinely provided different food; several denied foods |
| Registration | 20 | Registration versus on-site first-come supply, no-registration and stock limits |
| Time | 22 | AM/PM, midnight/noon, Korean ranges, invalid times and duplicate interpretations |
| Date | 20 | Korean/English date forms, year rollover, multiple dates and invalid dates |

Food-type expectations here use the internal parser vocabulary. Public display buckets, such as a
meal coupon displayed as a meal, are a separate contract and were not changed.
The prefilter is a recall-oriented candidate selector: a negative food text may legitimately be a
candidate. Being selected is never evidence that food is provided or that an event can be published.

## Measured results

The same 201 examples were run before and after the fixes. The stricter date/time comparisons were
also applied to the old parser before changing it; this exposes false extra times instead of merely
checking that one desired time appears somewhere in the result.

| Offline measure on these examples | Before | After |
| --- | ---: | ---: |
| Samples with any labelled mismatch (strict time/date checks) | 46 | 0 |
| Individual labelled mismatches | 54 | 0 |
| Rule food recall | 94.56% | 100% |
| Rule food precision | 83.23% | 100% |
| False food-provision detections | 28 | 0 |

All six labelled rule fields (food type, registration, supply, end condition, date, time) match their
expectations after the fixes. The evaluator now reports per-field counts as well as ratios and a
failed-sample count. Optional `exact_dates` and `exact_times` compare the entire ordered output,
including an empty expectation; historical examples retain their original subset contracts.
Unexpected candidate selections are reported. Text and JSON CLI modes return exit 1 on mismatches.

These figures describe a small, deliberately challenging regression set used to develop the fixes.
They are **not held-out production accuracy, model accuracy or a measurement of actual event recall**.
No AI stage was run. In particular, the prefilter's scores depend on the deliberately broad candidate
labels in these examples; they do not measure how many real inbox messages would warrant a model call.

## Fixes and safety boundaries

- Food evidence is checked by clause. A denial of meals no longer erases a separate coffee offer.
  Denied, uncertain, paid and lecture-material wording is excluded conservatively. A normal future
  promise such as `커피 제공 예정` still counts as explicit wording; `제공 여부 미정` does not.
- Text validation also requires genuine provision evidence in the original source facts. A model
  cannot remove a negative suffix from `커피 제공 안 함` and use `커피 제공` alone to publish it.
  The existing independently evidenced poster path and public eligibility gates remain in place.
- An explicit AM/PM span is parsed once. `1:30 pm` is `13:30`, rather than both `01:30` and `13:30`;
  invalid English 12-hour values such as `13pm` produce no time. Existing Korean range handling stays.
- First-come registration wording does not become a supply limit merely because a food offer appears
  later. Explicit no-registration first-come hand-outs and independent stock-limit wording are retained.
- `자유 입장` is explicit no-registration wording.

The initial focused check found two failures (68 passed): the no-registration hand-out lost its supply
limit, and an old test explicitly expected both interpretations of `1:30 pm`. The supply logic was
corrected. The old time assertion was updated to the single correct PM interpretation; none of the
correct labels, safety gates or thresholds was weakened. The next run had that one outdated assertion
left (69 passed); after the correction and added regressions, 283 focused checks passed.

## Reproduce

```bash
python scripts/eval_ggongbab.py --json
python -m pytest tests/ggongbab/test_gold_eval.py tests/ggongbab/test_discovery_phase1.py tests/ggongbab/test_parsers.py tests/ggongbab/test_miss_registry.py
python scripts/check_all.py
```

The first command is offline unless `--ai` is explicitly provided. An AI evaluation still requires its
own explicit call budget; this task neither sets that budget nor enables model calls automatically.
For future work, add independently reviewed examples from new failure categories or owner-approved,
san-itized incidents, and keep a separate unseen set before drawing conclusions about model quality.
