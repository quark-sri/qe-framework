"""Eval support for SPEC-207: the model to use, and the eval summary for the gate.

--eval-model replay  replays the outputs in evals/replay/ (default; no model access needed)
--eval-model broken  a stub that never gives a category (red-before-green evidence)
--eval-summary PATH  writes cases, runs, pass rate and variance cases as JSON
In a real project, a third choice calls the product's own model client.
"""
import json
from pathlib import Path

import pytest

REPLAY = Path(__file__).resolve().parent / "evals" / "replay"
RESULTS = {}  # case id -> (passed runs, runs)


def pytest_addoption(parser):
    parser.addoption("--eval-model", choices=["replay", "broken"], default="replay")
    parser.addoption("--eval-summary", default=None)


@pytest.fixture
def eval_models(request):
    """Return a function: case id -> one model per run."""
    if request.config.getoption("--eval-model") == "broken":
        return lambda case_id: [lambda prompt: "I am not sure"] * 5
    runs = [json.loads(p.read_text(encoding="utf-8"))["outputs"] for p in sorted(REPLAY.glob("run-*.json"))]
    return lambda case_id: [lambda prompt, out=run[case_id]: out for run in runs]


@pytest.fixture
def eval_record():
    def record(case_id, passed, runs):
        RESULTS[case_id] = (passed, runs)
    return record


def summary(results):
    passed = sum(p for p, _ in results.values())
    total = sum(r for _, r in results.values())
    return {"cases": len(results), "runs": min(r for _, r in results.values()),
            "pass_rate": round(passed / total, 3),
            "variance_cases": sum(1 for p, r in results.values() if 0 < p < r)}


def pytest_terminal_summary(terminalreporter, config):
    if not RESULTS:
        return
    result = summary(RESULTS)
    terminalreporter.write_line(f"eval summary: {json.dumps(result)}")
    for case_id, (p, r) in sorted(RESULTS.items()):
        if p < r:
            terminalreporter.write_line(f"eval case {case_id}: passed {p} of {r} runs")
    path = config.getoption("--eval-summary")
    if path:
        Path(path).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def pytest_collection_modifyitems(items):
    """Write each test's AQEF tags into the JUnit XML as properties named "tag".

    The Results Normalizer reads them, so tags set at run time (the eval cases) reach triage.
    """
    for item in items:
        for mark in item.iter_markers():
            if mark.name in ("cap", "req", "nfr", "defect", "owner", "quarantine"):
                item.user_properties += [("tag", f"{mark.name}:{value}") for value in mark.args]
            elif mark.name.startswith(("level_", "risk_", "suite_")):
                item.user_properties.append(("tag", mark.name.replace("_", ":", 1)))
