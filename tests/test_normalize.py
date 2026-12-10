"""Tests for the AQEF Results Normalizer (aqef-kit/bots/normalize.py)."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from jsonschema import Draft202012Validator

KIT = Path(__file__).resolve().parent.parent / "aqef-kit"
sys.path.insert(0, str(KIT / "bots"))
from normalize import main, normalize  # noqa: E402

SCHEMA = json.loads((KIT / "schemas" / "test-result.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
RUN = {"run_id": "r1", "env": "ci", "build": "7"}
CAPS = {"pay.refund": {"tier": "t1"}}

SOURCE = {"tests/test_refund.py": '''
pytestmark = [pytest.mark.cap("pay.refund"), pytest.mark.level_unit]

@pytest.mark.req("SPEC-9-AC1")
@pytest.mark.parametrize("x", [1, 2])
def test_late(x):
    assert x

@pytest.mark.nfr("perf")
@pytest.mark.suite_smoke
@pytest.mark.defect("BUG-881")
def test_speed():
    assert True

def test_untagged():
    assert True
'''}

JUNIT = """<testsuite>
<testcase classname="tests.test_refund" name="test_late[1]" time="0.012"/>
<testcase classname="tests.test_refund" name="test_late[2]" time="0.5">
  <failure type="AssertionError" message="order 4411 refund 12.50 rejected">trace</failure>
</testcase>
<testcase classname="tests.test_refund" name="test_late[2]" time="0.4"/>
<testcase classname="tests.test_refund" name="test_speed" time="1"><skipped/></testcase>
<testcase classname="tests.test_refund" name="test_untagged" time="0"><error message="boom"/></testcase>
<testcase classname="tests.test_other" name="test_gone" time="0"/>
</testsuite>"""


def run():
    return normalize([ET.fromstring(JUNIT)], SOURCE, CAPS, RUN, VALIDATOR)


def test_records_get_the_tags_of_their_source_test():
    records, _ = run()
    first = records[0]
    assert first == {"schema_version": 1, **RUN, "test_id": "tests/test_refund.py::test_late[1]",
                     "title": "test_late[1]", "level": "unit", "capability": "pay.refund",
                     "requirements": ["SPEC-9-AC1"], "status": "passed", "duration_ms": 12, "risk": "t1"}


def test_failure_gets_a_signature_without_numbers_and_a_rerun_gets_a_retry_index():
    records, _ = run()
    failed, rerun = records[1], records[2]
    assert failed["status"] == "failed"
    assert failed["error_message"] == "order 4411 refund 12.50 rejected"
    assert failed["error_signature"] == "AssertionError order N refund N.N rejected"
    assert (rerun["status"], rerun["retry_index"]) == ("passed", 1)


def test_optional_tags_and_skipped_status():
    records, _ = run()
    speed = records[3]
    assert (speed["status"], speed["nfr"], speed["suite"], speed["defects"]) == ("skipped", "perf", ["smoke"], ["BUG-881"])
    assert speed["requirements"] == []


def test_cases_that_cannot_be_normalized_are_listed():
    records, skipped = run()
    assert len(records) == 4
    assert [(s["case"], s["failed"]) for s in skipped] == [("tests/test_refund.py::test_untagged", True),
                                                           ("tests.test_other::test_gone", False)]
    assert "result schema" in skipped[0]["reason"]
    assert all(not list(VALIDATOR.iter_errors(r)) for r in records)


def test_cli_exit_codes(tmp_path, capsys):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_refund.py").write_text(SOURCE["tests/test_refund.py"], encoding="utf-8")
    (tmp_path / "caps").mkdir()
    (tmp_path / "caps" / "r.md").write_text("---\nid: cap.pay.refund\ntier: t1\n---\n", encoding="utf-8")
    junit = tmp_path / "results.xml"
    junit.write_text(JUNIT, encoding="utf-8")
    out = tmp_path / "results.jsonl"
    args = ["--results", str(junit), "--tests", str(tmp_path / "tests"), "--capabilities", str(tmp_path / "caps"),
            "--config", "none.yaml", "--run-id", "r1", "--out", str(out)]
    assert main(args) == 1  # the untagged failed test would be invisible to triage
    assert "FAILED, not normalized" in capsys.readouterr().out
    assert len(out.read_text(encoding="utf-8").splitlines()) == 4
    junit.write_text(JUNIT.replace('<error message="boom"/>', ""), encoding="utf-8")
    assert main(args) == 0
    junit.write_text("not xml", encoding="utf-8")
    assert main(args) == 3


def test_tags_in_the_junit_xml_are_added_to_the_source_tags():
    junit = """<testsuite><testcase classname="evals.test_e" name="test_case[E1]" time="0">
      <properties><property name="tag" value="req:SPEC-9-AC2"/><property name="tag" value="nfr:ai-safety"/>
      <property name="other" value="req:IGNORED"/></properties><failure message="no category"/></testcase></testsuite>"""
    source = {"evals/test_e.py": 'pytestmark = [pytest.mark.cap("pay.refund"), pytest.mark.level_eval]\n\n'
                                 'def test_case(case):\n    assert case\n'}
    records, skipped = normalize([ET.fromstring(junit)], source, CAPS, RUN, VALIDATOR)
    assert skipped == []
    assert (records[0]["requirements"], records[0]["nfr"], records[0]["level"]) == (["SPEC-9-AC2"], "ai-safety", "eval")


def test_a_case_with_junit_tags_but_no_source_test_is_still_normalized():
    junit = """<testsuite><testcase classname="RefundTest" name="late" time="0"><properties>
      <property name="tag" value="cap:pay.refund"/><property name="tag" value="level:api"/>
      <property name="tag" value="req:SPEC-9-AC1"/></properties></testcase></testsuite>"""
    records, skipped = normalize([ET.fromstring(junit)], {}, CAPS, RUN, VALIDATOR)
    assert (records[0]["test_id"], records[0]["risk"], skipped) == ("RefundTest::late", "t1", [])
