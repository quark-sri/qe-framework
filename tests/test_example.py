"""The worked examples (SPEC-142, SPEC-207) are regression tests for the framework."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "spec-142"
KIT = ROOT / "aqef-kit"
sys.path.insert(0, str(KIT / "bots"))
from gatekeeper import decide  # noqa: E402

CONFIG = yaml.safe_load((KIT / ".aqef" / "config.yaml").read_text(encoding="utf-8"))
METRICS = json.loads((EXAMPLE / "specs" / "SPEC-142" / "metrics.json").read_text(encoding="utf-8"))


def test_example_tests_pass():
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                          cwd=EXAMPLE, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "20 passed" in proc.stdout


def test_example_waits_for_h3_only_because_t1_always_does():
    res = decide(CONFIG, METRICS)
    assert (res["decision"], res["gates"]) == ("ESCALATE", ["H3"])
    assert res["reasons"] == ["tier t1 requires human gate H3"]
    assert res["advisories"] == ["NFR accessibility: not applicable: "
                                 "No user interface in this change (spec NFR, approved at H1)"]


def test_example_red_run_failed_every_test_the_green_run_passed():
    runs = EXAMPLE / "specs" / "SPEC-142" / "runs"
    assert "20 failed" in (runs / "1-red.txt").read_text(encoding="utf-8")
    assert "20 passed" in (runs / "2-green.txt").read_text(encoding="utf-8")


# --- SPEC-207: an AI feature on the eval path ------------------------------------

EXAMPLE_AI = ROOT / "examples" / "spec-207"
RUNS_AI = EXAMPLE_AI / "specs" / "SPEC-207" / "runs"
METRICS_AI = json.loads((EXAMPLE_AI / "specs" / "SPEC-207" / "metrics.json").read_text(encoding="utf-8"))


def run_ai_example(*args):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                          cwd=EXAMPLE_AI, capture_output=True, text=True)


def test_ai_example_unit_tests_and_evals_pass_with_the_replayed_runs(tmp_path):
    summary = tmp_path / "eval-summary.json"
    proc = run_ai_example("--eval-summary", str(summary))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "31 passed" in proc.stdout
    assert json.loads(summary.read_text(encoding="utf-8")) == METRICS_AI["eval"]


def test_ai_example_every_eval_case_fails_against_a_broken_model():
    proc = run_ai_example("-m", "level_eval", "--eval-model", "broken")
    assert proc.returncode == 1
    assert "14 failed" in proc.stdout


def test_ai_example_follows_up_on_the_missed_seeded_fault():
    res = decide(CONFIG, METRICS_AI)
    assert (res["decision"], res["exit_code"], res["gates"]) == ("FOLLOW_UP", 0, ["H3"])
    assert res["reasons"] == ["seeded fault detection: 0.88 is below 0.90"]
    assert res["advisories"] == ["eval variance cases: 1 (passed on some runs and failed on others: model_variance)"]


def test_ai_example_without_eval_results_fails_closed():
    res = decide(CONFIG, {k: v for k, v in METRICS_AI.items() if k != "eval"})
    assert res["decision"] == "FAIL"


def test_ai_example_evidence_files_match_the_metrics():
    assert "17 failed" in (RUNS_AI / "1-red.txt").read_text(encoding="utf-8")
    assert "17 passed" in (RUNS_AI / "2-green.txt").read_text(encoding="utf-8")
    assert "14 failed" in (RUNS_AI / "3-evals-red.txt").read_text(encoding="utf-8")
    assert "Detected 7/8" in (RUNS_AI / "7-seeded-faults.txt").read_text(encoding="utf-8")


# --- v0.6: the bots produce the required metrics of both examples ------------------

from metrics import OWNED, assemble, capability_info  # noqa: E402
from redgreen import check, read_junit  # noqa: E402
from traceability import collect, find_tests, trace  # noqa: E402


@pytest.mark.parametrize("example, spec, test_dirs, capabilities, red_runs, metrics", [
    (EXAMPLE, "SPEC-142", ["tests"], KIT / "domain" / "capabilities", ["1-red.xml"], METRICS),
    (EXAMPLE_AI, "SPEC-207", ["tests", "evals"], EXAMPLE_AI / "domain" / "capabilities",
     ["1-red.xml", "3-evals-red.xml"], METRICS_AI),
])
def test_bots_produce_the_hand_written_required_metrics(example, spec, test_dirs, capabilities, red_runs, metrics,
                                                        monkeypatch):
    """In the examples every test is new, so each test needs red evidence. The CI run was green."""
    monkeypatch.chdir(example)
    folder = Path("specs") / spec
    files = collect(test_dirs, CONFIG["test_guard"]["include"])
    traced = trace((folder / "spec.md").read_text(encoding="utf-8"), files)
    assert traced["untagged"] == [] and traced["unknown_criteria"] == []
    new = {path: [t["name"] for t in find_tests(text)] for path, text in files.items()}
    redgreen = check({p: n for p, n in new.items() if n}, read_junit([folder / "runs" / r for r in red_runs]))
    assert redgreen["no_red_evidence"] == [] and redgreen["passed_on_red"] == []
    built = assemble(traced, redgreen, {"test_guard_violations": 0}, capability_info(capabilities), failed=0)
    hand_written = {k: v for k, v in metrics.items() if k in OWNED}
    assert {k: v for k, v in built.items() if k in hand_written} == hand_written
    assert set(built) - set(hand_written) == {"test_guard_waived"}


# --- v0.7: the Results Normalizer on both examples ----------------------------------

from normalize import main as normalize_main  # noqa: E402


@pytest.mark.parametrize("example, test_dirs, capabilities, args, expected", [
    (EXAMPLE, ["tests"], KIT / "domain" / "capabilities", [], {"passed": 20}),
    (EXAMPLE_AI, ["tests", "evals"], EXAMPLE_AI / "domain" / "capabilities", [], {"passed": 31}),
    (EXAMPLE_AI, ["tests", "evals"], EXAMPLE_AI / "domain" / "capabilities",
     ["-m", "level_eval", "--eval-model", "broken"], {"failed": 14}),
])
def test_normalizer_writes_a_valid_record_for_every_test_case(example, test_dirs, capabilities, args, expected,
                                                               tmp_path, monkeypatch):
    junit, out = tmp_path / "results.xml", tmp_path / "results.jsonl"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={junit}", *args],
                   cwd=example, capture_output=True, text=True)
    monkeypatch.chdir(example)
    code = normalize_main(["--results", str(junit), "--tests", *test_dirs, "--capabilities", str(capabilities),
                           "--config", str(KIT / ".aqef" / "config.yaml"), "--run-id", "r1", "--out", str(out)])
    assert code == 0
    records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    statuses = {}
    for r in records:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    assert statuses == expected
    assert all(r["requirements"] or r.get("nfr") for r in records)
