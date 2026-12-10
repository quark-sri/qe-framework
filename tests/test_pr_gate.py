"""End-to-end test of bots/pr-gate.sh on a repo laid out like an adopter's (SPEC-142 as the change)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "aqef-kit"
EXAMPLE = ROOT / "examples" / "spec-142"
GREEN = '<testsuite><testcase classname="tests.test_refunds" name="test_x"/></testsuite>'

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    """Base commit: the kit only. Branch 'feature': adds SPEC-142 with its tests, code and red run."""
    for part in ("bots", "schemas", ".aqef"):
        shutil.copytree(KIT / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "domain" / "capabilities").mkdir(parents=True)
    shutil.copy(KIT / "domain" / "capabilities" / "payments.refund.md", tmp_path / "domain" / "capabilities")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "kit")
    git(tmp_path, "checkout", "-q", "-b", "feature")
    for part in ("tests", "src"):
        shutil.copytree(EXAMPLE / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    spec = tmp_path / "specs" / "SPEC-142"
    (spec / "runs").mkdir(parents=True)
    shutil.copy(EXAMPLE / "specs" / "SPEC-142" / "spec.md", spec)
    shutil.copy(EXAMPLE / "specs" / "SPEC-142" / "runs" / "1-red.xml", spec / "runs")
    (tmp_path / "results.xml").write_text(GREEN, encoding="utf-8")
    return tmp_path


def gate(repo, *results):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change", "--allow-empty")
    proc = subprocess.run(["bash", "bots/pr-gate.sh", "main", *results], cwd=repo, capture_output=True, text=True,
                          env={"PATH": subprocess.os.environ["PATH"], "PYTHON": sys.executable, "AQEF_TESTS": "tests"})
    return proc.returncode, (repo / "aqef-out" / "decision").read_text().strip(), proc.stdout


def test_t1_change_with_all_evidence_waits_for_h3(repo):
    """The optional metrics (mutation, seeded faults, NFR results) come from the team's own tools."""
    hand_written = json.loads((EXAMPLE / "specs" / "SPEC-142" / "metrics.json").read_text(encoding="utf-8"))
    tools = ("mutation_score", "seeded_fault_detection", "ui_share", "flake_rate", "nfr_results")
    (repo / "aqef-out" / "extra").mkdir(parents=True)
    (repo / "aqef-out" / "extra" / "tools.json").write_text(json.dumps({k: hand_written[k] for k in tools}))
    (repo / ".gitignore").write_text("aqef-out/\n")
    code, decision, out = gate(repo, "results.xml")
    assert (code, decision) == (2, "ESCALATE"), out
    gate_lines = out[out.index("AQEF gate:"):].splitlines()
    assert [line for line in gate_lines if line.startswith("  - ")] == ["  - tier t1 requires human gate H3"]


def test_t1_change_without_tool_results_lists_them_for_h3(repo):
    code, decision, out = gate(repo, "results.xml")
    assert (code, decision) == (2, "ESCALATE"), out
    assert "mutation score: no value" in out
    assert "4 of 4 criteria have a test" in out
    assert (repo / "aqef-out" / "results.jsonl").exists()


def test_missing_red_run_fails(repo):
    (repo / "specs" / "SPEC-142" / "runs" / "1-red.xml").unlink()
    code, decision, out = gate(repo, "results.xml")
    assert (code, decision) == (1, "FAIL"), out
    assert "red-before-green" in out


def test_without_test_results_the_defect_count_is_missing_and_the_gate_fails_closed(repo):
    code, decision, out = gate(repo)
    assert (code, decision) == (1, "FAIL"), out
    assert "new_product_defects" in out


def test_untagged_test_fails(repo):
    (repo / "tests" / "test_more.py").write_text("def test_untagged():\n    assert True\n", encoding="utf-8")
    code, decision, out = gate(repo, "results.xml")
    assert (code, decision) == (1, "FAIL"), out
    assert "untagged: tests/test_more.py::test_untagged" in out


def test_change_without_a_spec_runs_the_test_guard_only(repo):
    shutil.rmtree(repo / "specs")
    code, decision, out = gate(repo, "results.xml")
    assert (code, decision) == (0, "NO_SPEC"), out
