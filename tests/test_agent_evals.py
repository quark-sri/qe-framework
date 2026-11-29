"""AQEF-007: the eval check for AQEF's own agents."""
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from score_agent_evals import agent_hash, check_agent_evals  # noqa: E402

CASES = yaml.safe_load((ROOT / "evals" / "failure-triage" / "cases.yaml").read_text(encoding="utf-8"))
ALL_RIGHT = {c["id"]: c["expect"] for c in CASES["cases"]}


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "aqef-kit" / "agents").mkdir(parents=True)
    shutil.copy(ROOT / "aqef-kit" / "agents" / "failure-triage.md", tmp_path / "aqef-kit" / "agents")
    shutil.copytree(ROOT / "evals" / "failure-triage", tmp_path / "evals" / "failure-triage",
                    ignore=shutil.ignore_patterns("results.yaml"))
    return tmp_path


def write_results(repo, outputs, sha=None):
    data = {"agent": "failure-triage", "agent_sha256": sha or agent_hash(repo, "failure-triage"), "outputs": outputs}
    (repo / "evals" / "failure-triage" / "results.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def test_all_answers_right_is_clean(repo):
    write_results(repo, ALL_RIGHT)
    assert check_agent_evals(repo) == ([], {"failure-triage": (len(ALL_RIGHT), len(ALL_RIGHT))})


def test_no_results_fails(repo):
    assert "no results.yaml" in check_agent_evals(repo)[0][0]


def test_agent_file_changed_after_the_run_fails(repo):
    write_results(repo, ALL_RIGHT)
    agent = repo / "aqef-kit" / "agents" / "failure-triage.md"
    agent.write_text(agent.read_text(encoding="utf-8") + "\n- New rule.\n", encoding="utf-8")
    errors = check_agent_evals(repo)[0]
    assert len(errors) == 1 and "changed after the last eval run" in errors[0]


def test_missing_answer_fails(repo):
    write_results(repo, {k: v for k, v in ALL_RIGHT.items() if k != "FT-E3"})
    assert any("no answer for FT-E3" in e for e in check_agent_evals(repo)[0])


def test_one_wrong_answer_is_within_the_minimum(repo):
    write_results(repo, {**ALL_RIGHT, "FT-E8": "product_defect_new"})
    assert check_agent_evals(repo)[0] == []


def test_two_wrong_answers_fail_and_name_the_cases(repo):
    write_results(repo, {**ALL_RIGHT, "FT-E8": "product_defect_new", "FT-E11": "flaky"})
    errors = check_agent_evals(repo)[0]
    assert len(errors) == 1 and "score 9/11 is below 0.90" in errors[0]
    assert "FT-E11 gave 'flaky', expected 'product_defect_new'" in errors[0]


def test_eval_set_for_an_unknown_agent_fails(repo):
    shutil.copytree(repo / "evals" / "failure-triage", repo / "evals" / "no-such-agent")
    assert any("no agent file" in e for e in check_agent_evals(repo)[0])
