"""Panel runner: wait for the lab deployment before capturing, and never drop a finished review (2026-11-30)."""
import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("panel_deploy_wait", ROOT / "scripts/panel/deploy_wait.py")
deploy_wait = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy_wait)

LAB = "Vercel – babdoduk-lab"
PRODUCTION = "Vercel – babdoduk"


def payload(state, context=LAB):
    return {"state": state, "statuses": [{"context": PRODUCTION, "state": "success"}, {"context": context, "state": state}]}


class Clock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def run_wait(answers, **options):
    clock, calls = Clock(), []

    def fetch(repo, sha):
        calls.append((repo, sha))
        answer = answers[min(len(calls) - 1, len(answers) - 1)]
        if isinstance(answer, Exception):
            raise answer
        return answer

    result = deploy_wait.wait("abc1234", "owner/name", fetch=fetch, sleep=clock.sleep, clock=clock.clock, **options)
    return result, clock, calls


def test_only_the_lab_deployment_counts_not_production():
    # Production deploys from main; its success says nothing about the lab build the panel photographs.
    assert deploy_wait.lab_state(payload("success")) == "success"
    assert deploy_wait.lab_state({"statuses": [{"context": PRODUCTION, "state": "success"}]}) == "none"
    assert deploy_wait.lab_state(payload("pending")) == "pending"
    assert deploy_wait.lab_state(payload("failure")) == "failed" and deploy_wait.lab_state(payload("error")) == "failed"
    assert deploy_wait.lab_state({}) == "none"


def test_a_deployed_commit_does_not_wait():
    result, clock, calls = run_wait([payload("success")])
    assert result == "deployed" and clock.slept == [] and len(calls) == 1


def test_a_pending_deployment_is_waited_for_until_it_succeeds():
    result, clock, calls = run_wait([payload("pending"), payload("pending"), payload("success")])
    assert result == "deployed" and len(calls) == 3 and clock.now == 16


def test_a_deployment_that_never_finishes_times_out_at_the_limit():
    result, clock, calls = run_wait([payload("pending")], timeout=120)
    assert result == "timeout" and 120 <= clock.now < 130


def test_a_failed_deployment_stops_the_wait_at_once():
    result, clock, calls = run_wait([payload("pending"), payload("failure")])
    assert result == "failed" and len(calls) == 2


def test_a_commit_without_any_deployment_is_not_waited_for_long_and_never_blocks():
    result, clock, calls = run_wait([{"statuses": []}], none_grace=40)
    assert result == "unknown" and 40 <= clock.now < 50
    # A status that appears a few seconds after the push is still found.
    result, clock, calls = run_wait([{"statuses": []}, payload("pending"), payload("success")])
    assert result == "deployed"


def test_an_unreadable_status_never_blocks_a_run():
    assert run_wait([OSError("offline")])[0] == "unknown"
    assert run_wait([ValueError("bad json")])[0] == "unknown"


def test_the_repository_is_read_from_an_https_or_an_ssh_origin(tmp_path):
    for url in ("https://github.com/someone/Project.git", "git@github-alias:someone/Project.git", "https://github.com/someone/Project"):
        folder = tmp_path / str(abs(hash(url)))
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        subprocess.run(["git", "-C", str(folder), "remote", "add", "origin", url], check=True)
        assert deploy_wait.slug(folder) == "someone/Project"
    assert deploy_wait.slug(tmp_path / "missing") is None


def test_a_bad_commit_argument_prints_unknown_instead_of_querying(capsys):
    assert deploy_wait.main(["--sha", "not-a-commit", "--repo", "owner/name"]) == 0
    assert capsys.readouterr().out.strip() == "unknown"


def test_the_runner_waits_for_the_deployment_before_it_captures_and_reports_a_late_one():
    runner = (ROOT / "scripts/panel/auto.sh").read_text(encoding="utf-8")
    assert runner.index("deploy_wait.py") < runner.index("scripts/panel/capture.py")
    assert "|| deploy=unknown" in runner and "timeout*|failed*)" in runner


def test_the_runner_publishes_a_finished_review_even_when_lab_moved_and_says_so():
    runner = (ROOT / "scripts/panel/auto.sh").read_text(encoding="utf-8")
    # The old rule stopped here and the owner's own lab push during a run discarded a finished paid review.
    assert "결과 게시를 보류했어요" not in runner
    merge = runner[runner.index('moved=""'):runner.index("git push -q")]
    assert "git merge -q --no-edit origin/lab" in merge and "fail " in merge  # only an unmergeable result stops
    assert merge.count("fail ") == 1
    assert "평가하는 동안 실험 사이트 코드가 바뀌었어요" in runner and "바뀌기 전 화면을 본 거예요" in runner


def test_a_failure_after_the_review_finished_never_asks_for_another_paid_run():
    runner = (ROOT / "scripts/panel/auto.sh").read_text(encoding="utf-8")
    fail = runner[runner.index("fail() {"):runner.index('git -C "$REPO" fetch')]
    assert 'result.json' in fail and "다시 돌리지 말고" in fail and "평가 결과 올려줘" in fail
    assert "평가단 다시 돌려줘" in fail  # still said when there is no result to keep
