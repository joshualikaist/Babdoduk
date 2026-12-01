# Development cycle audit (2026-12-01)

Owner request: inspect all branches and reduce the time and repetition between an edit and a verified
result, including a language change if it helps. This pass keeps Python and JavaScript: the measured
costs were process startup, serialized checks and browser waits, rather than a demonstrated hot loop.

## Branch inventory

Audit base: `origin/lab` at `2a9a03cc0e8076900bfeb136caf4d030e48eaad4`. All 11 local branch heads and
3 remote branch heads were compared, using ancestry and patch equivalence where histories diverged.
The owner's original checkout is clean but old (`main` at `c30f8d2`); changes were made in an isolated
detached worktree from current lab, preserving the owner's no-extra-task-branch preference.

| Branches | Finding | Action |
| --- | --- | --- |
| `origin/lab`, `origin/main` | Production has 28 separately published data-bot commits absent by ancestry on lab; no missing production source commit | Preserve the publication history; no whole-branch promotion |
| `agent/claude/footer-no-contact`, `agent/claude/openai-showcase`, `agent/claude/push-sender-fix` | Already ancestors of lab | No reapplication |
| `release/1122` | All 24 commits absent by ancestry are patch-equivalent to existing lab changes | No repeated integration |
| `release/1124`, `release/1125`, `release/footer-1118`, `release/google-1118`, `release/links-1126`, `origin/release/1112` | Already ancestors of lab | Keep the references; no deletion or rebase |
| `agent/codex/followups-1113` | Two non-equivalent commits: browser-payload/helper work and a guarded rate-limit migration | Do not merge an old feature/migration bundle into the cycle-time fix; the migration remains a separate protected task |
| Detached panel/card-news worktrees | Runtime sources and previous review snapshots, not additional branches | Preserve them and their service references |

Existing task/release references, other worktrees, stashes and user edits are preserved. This task changes
no database migration, collector, secret or production deployment. Only the read-only tests workflow's execution and download-cache
configuration changes; schedules, triggers, permissions and visual baselines stay as before.

## Implemented changes

* `scripts/check_all.py --changed` sizes workers to the selected tests, capped at eight. Small unit files
  run directly; large files, browser tests and dynamic parameter matrices retain parallelism. `--plan` shows the selection and commands
  without running checks or claiming a pass.
* `scripts/check_all.py --ci` runs the same coverage as the previous tests workflow: chrome sync, content,
  the full pytest suite with only the site-UI matrix deselected, then that exact matrix test separately.
  CI runs `--part suite` and `--part site-ui` on independent machines concurrently. This avoids both
  resource competition and waiting for the other part; the union of the two parts is exactly `--ci`.
  The existing `tests` status is an aggregate that succeeds only when both partitions succeed, so an
  existing required-check rule cannot accept a green bulk suite while the matrix is red or missing.
  The production command still also runs the standalone food-hub gate. No assertion, fixture or tested
  viewport is dropped. Pytest retains its configured options; successful summaries include test counts.
* The tests workflow calls `--ci` and caches package downloads against both requirements files. Results
  are never cached, and every run still installs the pinned dependencies and executes the checks.
* `scripts/ci_status.py --wait --expect tests --expect site-ui` prints changed states while waiting and requires the named
  suite to appear. A completed failure returns immediately while unrelated jobs continue. Missing or
  pending jobs still return incomplete, and the bounded wait uses a monotonic clock.
* Panel capture retains ten pages, three devices, serial performance measurements, the GET/HEAD-only
  guard and the same facts/screenshots. After network quiet, it waits for font readiness and two frames
  instead of sleeping an extra 800 ms per view. Font readiness is bounded to eight seconds; failure is
  recorded on the affected view. No extra model call or live account is used.

## Controlled local measurements

Same Python, Chrome, checkout and inputs; before and after run sequentially. Captures use a local
synthetic server, so these measure tool overhead rather than live-site speed or review quality.

| Operation | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| One selected test file, same tests | 1.329 s (8 workers) | 0.394 s (direct) | 70% |
| Capture all 30 views | 46.528 s | 23.004 s | 51% |

For context, the three preceding successful remote tests workflows took 604, 614 and 532 seconds from
start to completion. Their duration includes installation and runner load. The new workflow's actual
timing must be observed after deployment; the local measurements do not establish a remote speedup.
The first version still ran the two stages sequentially in one runner and took 455 seconds (7m35s),
which led to the final two-runner split. Exact final timings are in the handoff.

Validation and exact final remote state are recorded in the task handoff. Relevant regressions are
covered by `tests/test_check_all.py`, `tests/test_ci_status.py` and `tests/test_panel_capture.py`. Synthetic
captures verify rendered text, all requested device views, written evidence and rejected POST requests.

References: [worker-count configuration](https://pytest-xdist.readthedocs.io/en/stable/distribution.html),
[dependency download caching](https://github.com/actions/setup-python/blob/main/docs/advanced-usage.md#caching-packages).
