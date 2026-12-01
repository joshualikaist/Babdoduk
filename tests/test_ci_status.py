"""Early, truthful CI feedback: no real network calls, sleeps or commits."""
import subprocess

import ci_status


def run(name, status="in_progress", conclusion=None, at="2026-12-01T01:00:00Z"):
    return {"name": name, "status": status, "conclusion": conclusion, "started_at": at}


def setup(monkeypatch, answers):
    clock, slept, polls = [0], [], []
    def fetch(sha):
        polls.append(sha)
        return answers[min(len(polls) - 1, len(answers) - 1)]
    def sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(ci_status, "check_runs", fetch)
    monkeypatch.setattr(ci_status.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ci_status.time, "sleep", sleep)
    monkeypatch.setattr(ci_status.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 0, "a" * 40))
    return slept, polls


def test_a_failure_returns_before_unrelated_pending_checks_finish(monkeypatch, capsys):
    slept, polls = setup(monkeypatch, [[run("tests", "completed", "failure"), run("e2e")]])
    assert ci_status.main(["--wait"]) == 1
    assert len(polls) == 1 and slept == []
    assert "failure" in capsys.readouterr().out


def test_expected_job_must_appear_even_if_preview_comment_is_already_green(monkeypatch, capsys):
    preview = run("Vercel Preview Comments", "completed", "success")
    slept, polls = setup(monkeypatch, [[preview], [preview, run("tests")],
                                       [preview, run("tests", "completed", "success")]])
    assert ci_status.main(["--wait", "--expect", "tests"]) == 0
    assert len(polls) == 3 and slept == [30, 30]
    text = capsys.readouterr().out
    assert "not started" in text and "in_progress" in text and "success" in text


def test_deadline_is_bounded_and_missing_checks_never_count_as_passed(monkeypatch):
    slept, polls = setup(monkeypatch, [[]])
    assert ci_status.main(["--wait", "--expect", "tests", "--timeout", "7"]) == 2
    assert slept == [7] and len(polls) == 2


def test_newer_rerun_replaces_a_previous_red_result():
    rows = ci_status.summarize([run("tests", "completed", "failure"),
                               run("tests", "completed", "success", "2026-12-01T02:00:00Z")])
    assert rows == [("tests", "completed", "success")] and not ci_status.failed(rows)
