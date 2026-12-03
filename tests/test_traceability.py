"""Tests for the AQEF Traceability Bot (aqef-kit/bots/traceability.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "aqef-kit" / "bots"))
from traceability import main, trace
from traceability import tests_in_file as scan  # noqa: E402

SPEC = """---
id: SPEC-9
nfr_not_applicable:
  accessibility: No user interface
---
# SPEC-9
- **SPEC-9-AC1** One.
- **SPEC-9-AC2:** Two.
- Not a criterion: SPEC-9-AC7 in plain text.
"""

PYTEST = '''
import pytest
pytestmark = [pytest.mark.cap("pay.refund"),
              pytest.mark.level_unit]

def helper():
    return 1

@pytest.mark.req("SPEC-9-AC1", "OTHER-1-AC1")
@pytest.mark.parametrize("x", [1, 2])
def test_one(x):
    assert x

@pytest.mark.nfr("perf")
def test_speed():
    assert True
'''

GHERKIN = """@cap:pay.refund @level:api
Feature: Refunds

  @req:SPEC-9-AC2
  Scenario: Late refund is rejected
    Then it is rejected

  Scenario: No tags here
    Then nothing
"""

JUNIT = """@Tag("cap:pay.refund") @Tag("level:api")
class RefundTest {
    @Test
    @Tag("req:SPEC-9-AC2")
    void lateRefundIsRejected() {
        assertThat(1).isEqualTo(1);
    }
}
"""

PLAYWRIGHT = """test('refund is rejected',
  { tag: ['@cap:pay.refund', '@req:SPEC-9-AC1', '@level:ui'] },
  async ({ page }) => { expect(1).toBe(1); });
test('untagged', async () => {});
"""


def names(text):
    return [(t["name"], {k: sorted(v) for k, v in t["tags"].items()}) for t in scan(text)]


def test_pytest_file_and_test_marks():
    assert names(PYTEST) == [
        ("test_one", {"cap": ["pay.refund"], "level": ["unit"], "req": ["OTHER-1-AC1", "SPEC-9-AC1"]}),
        ("test_speed", {"cap": ["pay.refund"], "level": ["unit"], "nfr": ["perf"]}),
    ]


def test_gherkin_feature_tags_apply_to_each_scenario():
    assert names(GHERKIN) == [
        ("Late refund is rejected", {"cap": ["pay.refund"], "level": ["api"], "req": ["SPEC-9-AC2"]}),
        ("No tags here", {"cap": ["pay.refund"], "level": ["api"]}),
    ]


def test_junit_class_and_method_tags():
    assert names(JUNIT) == [
        ("lateRefundIsRejected", {"cap": ["pay.refund"], "level": ["api"], "req": ["SPEC-9-AC2"]}),
    ]


def test_playwright_tag_option_belongs_to_its_own_test():
    assert names(PLAYWRIGHT) == [
        ("refund is rejected", {"cap": ["pay.refund"], "level": ["ui"], "req": ["SPEC-9-AC1"]}),
        ("untagged", {}),
    ]


def test_coverage_matrix_and_untagged_tests():
    res = trace(SPEC, {"t/test_a.py": PYTEST, "t/refund.feature": GHERKIN, "t/a.spec.ts": PLAYWRIGHT})
    assert res["feature"] == "SPEC-9"
    assert res["criteria_coverage"] == 1.0
    assert res["matrix"] == {"SPEC-9-AC1": ["t/a.spec.ts::refund is rejected", "t/test_a.py::test_one"],
                             "SPEC-9-AC2": ["t/refund.feature::Late refund is rejected"]}
    assert [(u["test"], u["missing"]) for u in res["untagged"]] == [
        ("t/a.spec.ts::untagged", ["cap", "level", "req or nfr"]),
        ("t/refund.feature::No tags here", ["req or nfr"]),
    ]
    assert res["capabilities"] == ["pay.refund"]
    assert res["nfr_not_applicable"] == {"accessibility": "No user interface"}


def test_partial_coverage_and_unknown_criterion():
    text = '@pytest.mark.cap("c")\n@pytest.mark.level_unit\n@pytest.mark.req("SPEC-9-AC5")\ndef test_x():\n    pass\n'
    res = trace(SPEC, {"test_x.py": text})
    assert (res["criteria_coverage"], res["covered"]) == (0.0, 0)
    assert res["unknown_criteria"] == [{"test": "test_x.py::test_x", "req": "SPEC-9-AC5"}]


def test_a_tag_set_at_run_time_is_present_but_not_counted():
    text = ('pytestmark = [pytest.mark.cap("c"), pytest.mark.level_eval]\n\n'
            '@pytest.mark.parametrize("case", [pytest.param(c, marks=pytest.mark.req(c["req"])) for c in CASES])\n'
            'def test_case(case):\n    assert case\n')
    res = trace(SPEC, {"evals/test_e.py": text})
    assert res["untagged"] == []
    assert res["dynamic_req_tags"] == ["evals/test_e.py::test_case"]
    assert res["criteria_coverage"] == 0.0


def test_spec_without_criteria_is_bad_input():
    with pytest.raises(ValueError, match="no acceptance criteria"):
        trace("# A spec\n- no IDs\n", {})


def test_cli_exit_codes(tmp_path, capsys):
    (tmp_path / "spec.md").write_text(SPEC, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text(PYTEST, encoding="utf-8")
    args = ["--spec", str(tmp_path / "spec.md"), "--tests", str(tmp_path / "tests"), "--config", "missing.yaml"]
    assert main(args) == 0
    assert "1 of 2 criteria have a test" in capsys.readouterr().out
    (tmp_path / "tests" / "refund.feature").write_text(GHERKIN, encoding="utf-8")
    assert main(args) == 1
    assert "untagged" in capsys.readouterr().out
    assert main(["--spec", str(tmp_path / "nothing.md"), "--tests", "x"]) == 3
