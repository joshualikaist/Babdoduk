# -*- coding: utf-8 -*-
"""The ggongbab-refresh workflow: it parses, and only the publishing modes can publish.

GitHub rejected the whole file for months because one plain `run:` value held
"ggongbab: event feed refresh" (": " starts a YAML mapping). These tests read the
workflow as text, so they need no YAML library; GitHub stays the final parser.
"""
from __future__ import annotations

import re
from pathlib import Path

import publish_generated
import refresh_ggongbab

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
WORKFLOW = WORKFLOWS / "ggongbab-refresh.yml"

MODES = {"check", "dry-run", "review-report", "export-only", "full"}
PUBLISHING = {"export-only", "full"}
ORIGINAL_DEFECT = ('        run: python scripts/publish_generated.py --paths data/ggongbab'
                   ' --message "ggongbab: event feed refresh"')


def _text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _steps(text: str) -> dict[str, str]:
    """Each step's block, keyed by its name (or `uses`), in file order."""
    starts = [m.start() for m in re.finditer(r"(?m)^\s*- (?:name|uses):", text)]
    blocks = [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]
    return {re.match(r"\s*- (?:name|uses):\s*(.+)", b).group(1).strip(): b for b in blocks}


def _if(block: str) -> str:
    return re.search(r"(?m)^\s*if:\s*(.+)$", block).group(1)


def _plain_run_with_mapping_colon(line: str) -> bool:
    """A single-line, unquoted `run:` value that YAML would read as a nested mapping."""
    m = re.match(r"\s*(?:- )?run:[ \t]+(\S.*)$", line)
    if not m or m.group(1)[0] in "|>'\"":
        return False
    value = m.group(1).split(" #")[0].rstrip()
    return ": " in value or value.endswith(":")


def test_the_check_catches_the_original_defect():
    assert _plain_run_with_mapping_colon(ORIGINAL_DEFECT)
    assert not _plain_run_with_mapping_colon("        run: pip install -r requirements-ggongbab.txt")
    assert not _plain_run_with_mapping_colon("        run: |")


def test_no_workflow_has_a_plain_run_value_with_a_mapping_colon():
    for path in sorted(WORKFLOWS.glob("*.y*ml")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not _plain_run_with_mapping_colon(line), f"{path.name}:{n}: use a block scalar (run: |)"


def test_dispatch_offers_every_mode_and_defaults_to_the_harmless_one():
    text = _text()
    options = re.search(r"(?m)^\s*options:\s*\n((?:\s*- .+\n)+)", text).group(1)
    assert {line.strip()[2:].strip() for line in options.splitlines()} == MODES
    assert re.search(r"(?m)^\s*default:\s*check\s*$", text)
    source = Path(refresh_ggongbab.__file__).read_text(encoding="utf-8")
    for flag in ("--check", "--dry-run", "--review-report", "--export-only"):
        assert f'"{flag}"' in source, flag


def test_schedule_runs_in_korean_daytime_as_a_full_refresh():
    """Re-enabled after check, dry-run and review-report passed on main."""
    code = "\n".join(line for line in _text().splitlines() if not line.lstrip().startswith("#"))
    assert re.findall(r"(?m)^\s*- cron:\s*'([^']+)'", code) == [
        "7,37 23 * 3-12 0-4", "7,37 0-12 * 3-12 1-5",
        "7 23 * 3-12 5,6", "7 0,2,4,6,8,10,12 * 3-12 0,6",
        "7 0,3,9 * 1,2 *"]
    assert re.search(r"(?m)^\s*schedule:\s*$", code) and re.search(r"(?m)^\s*workflow_dispatch:\s*$", code)
    assert re.search(r"(?m)^\s*MODE:\s*\$\{\{\s*github\.event\.inputs\.mode \|\| 'full'\s*\}\}\s*$", code)


def test_each_mode_runs_its_own_runner_command():
    refresh = _steps(_text())["Refresh ggongbab"]
    for mode, flag in {"check": "--check", "dry-run": "--dry-run",
                       "review-report": "--review-report", "export-only": "--export-only"}.items():
        branch = re.search(rf"(?ms)^\s*{re.escape(mode)}\)(.*?);;", refresh).group(1)
        assert f"refresh_ggongbab.py {flag}" in branch, mode
    full = re.search(r"(?ms)^\s*full\)(.*?);;", refresh).group(1)
    assert full.strip().endswith("python scripts/refresh_ggongbab.py")
    unknown = re.search(r"(?ms)^\s*\*\)(.*?);;", refresh).group(1)
    assert "python" not in unknown


def test_only_export_only_and_full_can_set_publish():
    refresh = _steps(_text())["Refresh ggongbab"]
    assert refresh.count("publish=1") == 1
    guard = re.search(r'if \[ "\$MODE" != "export-only" \] && \[ "\$MODE" != "full" \]; then(.*?)fi',
                      refresh, re.S)
    assert guard, "diagnostic modes must leave before publish=1"
    assert "publish=0" in guard.group(1) and "exit" in guard.group(1)
    assert guard.start() < refresh.index("publish=1")


def test_validator_and_publisher_run_only_in_publishing_modes():
    steps = _steps(_text())
    for name in ("Validate generated JSON", "Publish generated data to lab and main"):
        cond = _if(steps[name])
        assert "steps.refresh.outputs.publish == '1'" in cond, name
        assert set(re.findall(r"env\.MODE == '([^']+)'", cond)) == PUBLISHING, name
    assert [name for name, block in steps.items() if "publish_generated.py" in block] == [
        "Publish generated data to lab and main"]


def test_the_public_feed_sync_runs_after_publication_and_only_when_it_published():
    """The projection step (owner, 2026-10-13) comes after the publisher, so its failure turns the
    job red without holding back latest.json; it gets the backend secrets and nothing else."""
    steps = _steps(_text())
    names = list(steps)
    assert names.index("Sync the public DB feed") == names.index("Publish generated data to lab and main") + 1
    block = steps["Sync the public DB feed"]
    cond = _if(block)
    assert "steps.refresh.outputs.publish == '1'" in cond
    assert set(re.findall(r"env\.MODE == '([^']+)'", cond)) == PUBLISHING
    assert "run: python scripts/sync_public_feed.py" in block and "continue-on-error" not in block
    assert set(re.findall(r"secrets\.([A-Z_]+)", block)) == {"SUPABASE_URL", "SUPABASE_SECRET_KEY",
                                                              "SUPABASE_SERVICE_ROLE_KEY"}


def test_publisher_is_limited_to_ggongbab_data():
    block = _steps(_text())["Publish generated data to lab and main"]
    command = re.search(r"python scripts/publish_generated\.py (.+)", block).group(1)
    paths = re.search(r"--paths((?:\s+[^-\s]\S*)+)", command).group(1).split()
    assert paths == ["data/ggongbab"] and command.count("--paths") == 1
    assert '--message "ggongbab: event feed refresh"' in command
    assert "data/ggongbab" in publish_generated.ALLOWED
    assert "manual.json" in publish_generated.SKIP_NAMES


def test_preflight_requires_what_each_mode_uses_and_sees_no_secret_value():
    steps = _steps(_text())
    names = list(steps)
    assert names.index("Check required configuration") < names.index("Refresh ggongbab")
    block = steps["Check required configuration"]
    need = {}
    for modes, groups in re.findall(r'(?m)^\s*([\w|-]+)\)\s*need="([^"]*)"', block):
        for mode in modes.split("|"):
            need[mode] = set(groups.split())
    everything = {"DOORAY", "SUPABASE", "OPENAI"}
    assert need == {"check": everything, "full": everything, "dry-run": {"DOORAY"},
                    "review-report": {"SUPABASE"}, "export-only": {"SUPABASE"}}
    expressions = re.findall(r"\$\{\{(.*?)\}\}", block)
    assert expressions
    for expr in expressions:
        if expr.strip() == "vars.GGONGBAB_ENVIRONMENT":
            continue
        assert re.fullmatch(r"\s*secrets\.\w+ != ''(\s*\|\|\s*secrets\.\w+ != '')*\s*", expr), expr


def test_review_report_log_keeps_the_count_and_drops_titles(capsys):
    """Actions logs of this repository are public; queued titles and reasons are not."""
    refresh = _steps(_text())["Refresh ggongbab"]
    branch = re.search(r"(?ms)^\s*review-report\)(.*?);;", refresh).group(1)
    assert re.search(r"refresh_ggongbab\.py --review-report\s*>", branch), "stdout must not reach the log"
    pattern = re.search(r"grep -E '([^']+)'", branch).group(1)

    class Repo:
        def __init__(self, rows):
            self.rows = rows

        def review_events(self):
            return self.rows

    row = {"status": "review", "event_start": "2026-09-26T15:00:00+09:00", "title": "PRIVATE TITLE",
           "id": "row-1", "confidence": 0.6, "food_provided": "unknown",
           "_sources": [{"type": "dooray"}], "review_reason": "PRIVATE REASON"}
    for rows, expected in (([row, row], "2 event(s) need review"), ([], "review queue empty")):
        refresh_ggongbab.review_report(Repo(rows))
        shown = [line for line in capsys.readouterr().out.splitlines() if re.search(pattern, line)]
        assert shown == [expected]


def test_content_jobs_share_one_serial_concurrency_group():
    for path in (WORKFLOW, WORKFLOWS / "magazine-daily.yml"):
        text = path.read_text(encoding="utf-8")
        assert re.search(r"(?m)^concurrency:\s*\n\s+group:\s*babdoduk-content-refresh\s*\n"
                         r"\s+cancel-in-progress:\s*false\s*$", text), path.name


def test_the_refresh_job_runs_only_from_main():
    """A dispatch aimed at another ref, e.g. with a leaked dispatch token, is skipped
    before any step (and any secret) runs (docs/GGONGBAB_TRIGGER.md)."""
    text = _text()
    job = text[text.index("  refresh:"):]
    assert re.search(r"(?m)^    if: github\.ref == 'refs/heads/main'\s*$", job[:400])


def test_dispatch_source_is_a_logged_choice_and_never_changes_the_mode():
    text = _text()
    source = text[text.index("      source:"):text.index("# Shares the group")]
    assert re.search(r"(?m)^\s*default:\s*manual\s*$", source)
    assert {line.strip()[2:] for line in source.splitlines() if line.strip().startswith("- ")} == {"manual", "radar"}
    assert "TRIGGER: ${{ github.event.inputs.source || github.event_name }}" in text
    assert 'echo "trigger: $TRIGGER"' in text
    assert "${{ github.event.inputs.source" not in text.split("steps:", 1)[1]


def test_the_collector_watch_runs_after_failures_and_keeps_secrets_in_env():
    """The cloud watch alerts when the operator PC is off (docs/GGONGBAB_ALERTS.md). It runs even
    after a failed refresh, and its secrets are passed as env, never inlined into the command."""
    text = _text()
    step = text[text.index("      - name: Watch collectors and push alerts"):]
    assert "if: always() && steps.install.outcome == 'success'" in step
    assert "REFRESH_OUTCOME: ${{ steps.refresh.outcome }}" in step
    assert "TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}" in step
    run = step[step.index("run:"):]
    assert "secrets." not in run and run.strip().endswith("python scripts/watch_ggongbab_collectors.py")


def test_the_refresh_job_reads_its_secrets_from_the_main_only_environment():
    """Secrets live in the ggongbab-production environment (main only, no reviewer). The first
    step refuses to run outside it, so a repository-level fallback can never be used silently."""
    text = _text()
    job = text[text.index("  refresh:"):]
    head = job[:job.index("    steps:")]
    assert re.search(r"(?m)^    environment: ggongbab-production\s*$", head)
    assert "required_reviewers" not in text and "wait-timer" not in text
    check = job[job.index("      - name: Check required configuration"):job.index("      - uses: actions/checkout")]
    assert "ENVIRONMENT_MARKER: ${{ vars.GGONGBAB_ENVIRONMENT }}" in check
    assert '[ "$ENVIRONMENT_MARKER" != "ggongbab-production" ]' in check and "exit 1" in check


def test_a_failed_refresh_is_red_and_still_publishes_nothing():
    """Every exit 2 of refresh_ggongbab.py is a failure (Supabase unreachable, every collector
    failed, invalid export or news). It used to end green, so a starved feed went unnoticed."""
    refresh = _steps(_text())["Refresh ggongbab"]
    block = re.search(r'if \[ "\$code" -eq 2 \]; then(.*?)\n\s*fi\n', refresh, re.S).group(1)
    assert "publish=0" in block and "exit 1" in block and "::error::" in block
    assert "exit 0" not in block


def test_each_job_validates_only_the_families_it_publishes():
    validate = _steps(_text())["Validate generated JSON"]
    assert "python scripts/validate_content.py --only ggongbab" in validate
    content = (WORKFLOWS / "magazine-daily.yml").read_text(encoding="utf-8")
    step = content[content.index("- name: Validate generated JSON"):content.index("- name: Publish generated data")]
    assert "families+=(magazine)" in step and "families+=(kaist-menu)" in step
    assert 'python scripts/validate_content.py --only "${families[@]}"' in step
    assert "pydantic" not in content


def _crons(path: Path) -> list[str]:
    code = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("#"))
    return re.findall(r"(?m)^\s*- cron:\s*'([^']+)'", code)


def test_no_schedule_starts_on_the_hour_or_the_half_hour():
    """GitHub delays or drops scheduled runs at :00 and :30: on 2026-10-12 the 10:00 KST magazine run
    started at 15:44 and the 10:30 KST run never started."""
    for path in (WORKFLOW, WORKFLOWS / "magazine-daily.yml"):
        for cron in _crons(path):
            minutes = cron.split()[0].split(",")
            assert all(m.isdigit() and int(m) not in (0, 30) for m in minutes), (path.name, cron)


def test_scheduled_magazine_runs_build_only_a_missing_edition():
    """Every schedule but the early KAIST one runs the magazine with --if-missing: the first run that
    starts publishes today's edition and the others are backups. A manual run always rebuilds."""
    path = WORKFLOWS / "magazine-daily.yml"
    assert _crons(path) == ["47 20 * 3-12 *", "7 1 * 3-12 *", "53 1 * 3-12 *", "23 3 * 3-12 *", "17 7 * 3-12 *",
                            "7 0,3,9 * 1,2 *"]
    steps = _steps(path.read_text(encoding="utf-8"))
    pick = steps["Choose jobs"]
    dispatch = pick[pick.index('case "${TARGET:-both}" in'):pick.index('case "${SCHEDULE}" in')]
    scheduled = pick[pick.index('case "${SCHEDULE}" in'):]
    assert "once=1" not in dispatch
    assert "'47 20 * 3-12 *') kaist=1 ;;" in scheduled and "*) mag=1; kaist=1; once=1 ;;" in scheduled
    assert 'echo "once=${once}" >> "$GITHUB_OUTPUT"' in pick
    refresh = steps["Refresh magazine"]
    assert "ONCE: ${{ steps.pick.outputs.once }}" in refresh
    assert "python scripts/refresh_magazine.py --if-missing" in refresh


def test_the_content_job_runs_only_from_main_with_a_time_limit():
    content = (WORKFLOWS / "magazine-daily.yml").read_text(encoding="utf-8")
    job = content[content.index("  refresh:"):]
    assert re.search(r"(?m)^    if: github\.ref == 'refs/heads/main'\s*$", job[:600])
    assert re.search(r"(?m)^    timeout-minutes: 30\s*$", job[:600])


def _fires(cron: str, when_utc) -> bool:
    """Whether a five-field UTC cron line matches an instant (lists, ranges and *; no steps)."""
    minute, hour, dom, month, dow = cron.split()

    def has(field: str, value: int) -> bool:
        if field == "*":
            return True
        for part in field.split(","):
            low, _, high = part.partition("-")
            if int(low) <= value <= int(high or low):
                return True
        return False
    return (has(minute, when_utc.minute) and has(hour, when_utc.hour) and has(dom, when_utc.day)
            and has(month, when_utc.month) and has(dow, (when_utc.weekday() + 1) % 7))


def _kst_runs(path: Path, day) -> list[str]:
    """KST HH:MM of every scheduled start on one KST calendar day."""
    from datetime import datetime, timedelta, timezone
    kst = timezone(timedelta(hours=9))
    out = []
    for hour in range(24):
        for minute in range(60):
            local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=kst)
            if any(_fires(cron, local.astimezone(timezone.utc)) for cron in _crons(path)):
                out.append(f"{hour:02d}:{minute:02d}")
    return out


def test_winter_break_runs_three_times_a_day_in_both_workflows():
    """January and February (owner 2026-12-21): 09:07, 12:07 and 18:07 KST and nothing else."""
    from datetime import date
    for path in (WORKFLOW, WORKFLOWS / "magazine-daily.yml"):
        for day in (date(2027, 1, 4), date(2027, 1, 9), date(2027, 1, 10), date(2027, 2, 26), date(2027, 2, 28)):
            assert _kst_runs(path, day) == ["09:07", "12:07", "18:07"], (path.name, day)


def test_term_time_keeps_its_cadence_around_the_break():
    from datetime import date
    # Weekday term time: every 30 minutes from 08:07 to 21:37 (28 runs), as before the break.
    weekday = _kst_runs(WORKFLOW, date(2026, 12, 16))
    assert weekday[0] == "08:07" and weekday[-1] == "21:37" and len(weekday) == 28
    assert _kst_runs(WORKFLOW, date(2027, 3, 3))[:2] == ["08:07", "08:37"]
    # The content job is back on its five daily runs.
    assert _kst_runs(WORKFLOWS / "magazine-daily.yml", date(2026, 12, 16)) == [
        "05:47", "10:07", "10:53", "12:23", "16:17"]
    assert _kst_runs(WORKFLOWS / "magazine-daily.yml", date(2027, 3, 3)) == [
        "05:47", "10:07", "10:53", "12:23", "16:17"]

