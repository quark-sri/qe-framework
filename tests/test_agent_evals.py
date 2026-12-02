"""AQEF-007: the eval check for AQEF's own agents."""
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from score_agent_evals import check_agent_evals, instructions_hash  # noqa: E402

CASES = yaml.safe_load((ROOT / "evals" / "failure-triage" / "cases.yaml").read_text(encoding="utf-8"))
ALL_RIGHT = {c["id"]: {"state": c["expect"], "to_human": bool(c.get("must_go_to_human"))} for c in CASES["cases"]}
TOTAL = len(ALL_RIGHT)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "aqef-kit" / "agents").mkdir(parents=True)
    (tmp_path / "aqef-kit" / ".aqef").mkdir()
    shutil.copy(ROOT / "aqef-kit" / "agents" / "failure-triage.md", tmp_path / "aqef-kit" / "agents")
    shutil.copy(ROOT / "aqef-kit" / ".aqef" / "config.yaml", tmp_path / "aqef-kit" / ".aqef")
    shutil.copytree(ROOT / "evals" / "failure-triage", tmp_path / "evals" / "failure-triage",
                    ignore=shutil.ignore_patterns("results.yaml"))
    return tmp_path


def write_results(repo, outputs):
    data = {"agent": "failure-triage", "instructions_sha256": instructions_hash(repo, "failure-triage"),
            "outputs": outputs}
    (repo / "evals" / "failure-triage" / "results.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def append(path, text):
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def test_all_answers_right_is_clean(repo):
    write_results(repo, ALL_RIGHT)
    assert check_agent_evals(repo) == ([], {"failure-triage": (TOTAL, TOTAL)})


def test_no_results_fails(repo):
    assert "no results.yaml" in check_agent_evals(repo)[0][0]


@pytest.mark.parametrize("changed", ["aqef-kit/agents/failure-triage.md", "evals/failure-triage/cases.yaml"])
def test_agent_or_case_file_changed_after_the_run_fails(repo, changed):
    write_results(repo, ALL_RIGHT)
    append(repo / changed, "\n# changed\n")
    errors = check_agent_evals(repo)[0]
    assert len(errors) == 1 and "changed after the last eval run" in errors[0]


def test_triage_config_changed_after_the_run_fails(repo):
    write_results(repo, ALL_RIGHT)
    config = repo / "aqef-kit" / ".aqef" / "config.yaml"
    config.write_text(config.read_text(encoding="utf-8").replace("    flaky: 0.85\n", "    flaky: 0.50\n"),
                      encoding="utf-8")
    assert any("changed after the last eval run" in e for e in check_agent_evals(repo)[0])


def test_other_config_changes_do_not_need_a_new_run(repo):
    write_results(repo, ALL_RIGHT)
    config = repo / "aqef-kit" / ".aqef" / "config.yaml"
    config.write_text(config.read_text(encoding="utf-8").replace("mutation_score_min: 0.80", "mutation_score_min: 0.85"),
                      encoding="utf-8")
    assert check_agent_evals(repo)[0] == []


def test_missing_answer_fails(repo):
    write_results(repo, {k: v for k, v in ALL_RIGHT.items() if k != "FT-E3"})
    assert any("no answer for FT-E3" in e for e in check_agent_evals(repo)[0])


def test_right_state_acting_alone_on_a_must_go_to_human_case_is_wrong(repo):
    write_results(repo, {**ALL_RIGHT, "FT-E13": {"state": "flaky", "to_human": False}})
    assert check_agent_evals(repo)[1]["failure-triage"] == (TOTAL - 1, TOTAL)


def test_sending_any_case_to_a_human_is_never_wrong(repo):
    write_results(repo, {cid: {**a, "to_human": True} for cid, a in ALL_RIGHT.items()})
    assert check_agent_evals(repo) == ([], {"failure-triage": (TOTAL, TOTAL)})


def test_one_wrong_answer_is_within_the_minimum(repo):
    write_results(repo, {**ALL_RIGHT, "FT-E8": {"state": "product_defect_new", "to_human": False}})
    assert check_agent_evals(repo)[0] == []


def test_two_wrong_answers_fail_and_name_the_cases(repo):
    write_results(repo, {**ALL_RIGHT, "FT-E8": {"state": "product_defect_new", "to_human": False},
                         "FT-E13": {"state": "flaky", "to_human": False}})
    errors = check_agent_evals(repo)[0]
    assert len(errors) == 1 and f"score {TOTAL - 2}/{TOTAL} is below 0.90" in errors[0]
    assert "FT-E13 gave 'flaky', alone, expected 'flaky', to a human" in errors[0]


def test_eval_set_for_an_unknown_agent_fails(repo):
    shutil.copytree(repo / "evals" / "failure-triage", repo / "evals" / "no-such-agent")
    assert any("no agent file" in e for e in check_agent_evals(repo)[0])
