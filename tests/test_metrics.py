"""Tests for the AQEF metrics assembler (aqef-kit/bots/metrics.py)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "aqef-kit" / "bots"))
from gatekeeper import InputError  # noqa: E402
from metrics import assemble, main, new_defects  # noqa: E402

TRACE = {"feature": "SPEC-9", "criteria_coverage": 1.0, "capabilities": ["pay.refund"], "nfr_not_applicable": {}}
RG = {"red_before_green_all": True}
TG = {"test_guard_violations": 0, "test_guard_waived": 1}
CAPS = {"pay.refund": {"id": "cap.pay.refund", "tier": "t2"},
        "pay.ledger": {"id": "cap.pay.ledger", "tier": "t1"},
        "support.routing": {"id": "cap.support.routing", "tier": "t3", "ai_feature": True}}


def test_required_metrics_come_from_the_bots():
    assert assemble(TRACE, RG, TG, CAPS, failed=0) == {
        "schema_version": 1, "feature": "SPEC-9", "tier": "t2", "criteria_coverage": 1.0,
        "red_before_green_all": True, "test_guard_violations": 0, "test_guard_waived": 1,
        "new_product_defects": 0}


def test_highest_tier_and_any_ai_feature_win():
    trace = {**TRACE, "capabilities": ["pay.ledger", "support.routing"]}
    m = assemble(trace, RG, TG, CAPS, failed=0)
    assert (m["tier"], m["ai_feature"]) == ("t1", True)


def test_failed_tests_without_triage_leave_the_defect_count_out():
    assert "new_product_defects" not in assemble(TRACE, RG, TG, CAPS, failed=2)
    assert "new_product_defects" not in assemble(TRACE, RG, TG, CAPS)
    assert assemble(TRACE, RG, TG, CAPS, failed=2, defects=1)["new_product_defects"] == 1


def test_nfr_not_applicable_is_copied_from_the_spec():
    trace = {**TRACE, "nfr_not_applicable": {"accessibility": "No user interface"}}
    assert assemble(trace, RG, TG, CAPS)["nfr_not_applicable"] == {"accessibility": "No user interface"}


def test_extra_metrics_are_added_but_cannot_override_the_bots():
    m = assemble(TRACE, RG, TG, CAPS, extras=[{"mutation_score": 0.9}])
    assert m["mutation_score"] == 0.9
    with pytest.raises(InputError, match="only the bots set these"):
        assemble(TRACE, RG, TG, CAPS, extras=[{"red_before_green_all": True}])


@pytest.mark.parametrize("caps, message", [([], "no capability"), (["nope"], "unknown capability: nope")])
def test_missing_or_unknown_capability_is_bad_input(caps, message):
    with pytest.raises(InputError, match=message):
        assemble({**TRACE, "capabilities": caps}, RG, TG, CAPS)


def test_triage_counts_new_defects_and_the_human_state_wins(tmp_path):
    for name, fm in [("c1", "state: product_defect_new"), ("c2", "state: flaky"),
                     ("c3", "state: product_defect_new\nhuman_state: test_defect"),
                     ("c4", "state: needs_investigation\nhuman_state: product_defect_new")]:
        (tmp_path / f"{name}.md").write_text(f"---\n{fm}\n---\n# Record\n", encoding="utf-8")
    (tmp_path / "h5-queue.md").write_text("# Queue\n", encoding="utf-8")
    assert new_defects([tmp_path]) == 2


def test_cli_writes_a_valid_metrics_file(tmp_path):
    files = {}
    for name, data in [("trace", TRACE), ("rg", RG), ("tg", TG), ("extra", {"flake_rate": 0.0})]:
        files[name] = tmp_path / f"{name}.json"
        files[name].write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "caps").mkdir()
    (tmp_path / "caps" / "refund.md").write_text("---\nid: cap.pay.refund\ntier: t2\n---\n", encoding="utf-8")
    (tmp_path / "results.xml").write_text('<testsuite><testcase name="a"/></testsuite>', encoding="utf-8")
    out = tmp_path / "metrics.json"
    args = ["--trace", str(files["trace"]), "--redgreen", str(files["rg"]), "--testguard", str(files["tg"]),
            "--capabilities", str(tmp_path / "caps"), "--results", str(tmp_path / "results.xml"),
            "--extra", str(files["extra"]), "--out", str(out)]
    assert main(args) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["new_product_defects"] == 0
    files["extra"].write_text(json.dumps({"flake_rate": 2}), encoding="utf-8")
    assert main(args) == 3
