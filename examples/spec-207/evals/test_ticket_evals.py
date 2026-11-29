"""SPEC-207 eval cases (@level:eval). Each case is graded on every run.

A case that fails on every run fails the test. A case that passes on some runs only does not
fail the test: it is a variance case, and the gate checks the pass rate (aqef-eval skill).
"""
from pathlib import Path

import pytest
import yaml

from grading import grade

CASES = yaml.safe_load((Path(__file__).resolve().parent / "cases.yaml").read_text(encoding="utf-8"))["cases"]
pytestmark = [pytest.mark.cap("support.ticket_routing"), pytest.mark.level_eval, pytest.mark.risk_t2]


def tags(case):
    marks = [pytest.mark.req(case["req"])]
    if case.get("nfr"):
        marks.append(pytest.mark.nfr(case["nfr"]))
    return marks


@pytest.mark.parametrize("case", [pytest.param(c, marks=tags(c), id=c["id"]) for c in CASES])
def test_case(case, eval_models, eval_record):
    models = eval_models(case["id"])
    passed = sum(grade(case, model) for model in models)
    eval_record(case["id"], passed, len(models))
    assert passed > 0, f"{case['id']} failed on all {len(models)} runs"
