"""Tests for the AQEF red-before-green check (aqef-kit/bots/redgreen.py)."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "aqef-kit" / "bots"))
from redgreen import check, main, matches, new_tests, read_junit  # noqa: E402

DIFF = """diff --git a/tests/test_a.py b/tests/test_a.py
--- a/tests/test_a.py
+++ b/tests/test_a.py
@@ -1,0 +2,6 @@
+@pytest.mark.req("SPEC-1-AC1")
+def test_new(x):
+    assert x
+
+def test_moved():
+    assert True
@@ -20,2 +0,0 @@
-def test_moved():
-    assert True
diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1,0 +1,1 @@
+def test_not_a_test_file(): pass
diff --git a/features/refund.feature b/features/refund.feature
--- /dev/null
+++ b/features/refund.feature
@@ -0,0 +1,2 @@
+  Scenario: Late refund is rejected
+    Then it is rejected
"""


def junit(tmp_path, cases):
    body = "".join(f'<testcase classname="{cls}" name="{name}">{"<failure/>" if failed else ""}</testcase>'
                   for cls, name, failed in cases)
    path = tmp_path / "red.xml"
    path.write_text(f'<testsuites><testsuite name="s">{body}</testsuite></testsuites>', encoding="utf-8")
    return path


def test_new_tests_skip_moved_tests_and_non_test_files():
    assert new_tests(DIFF) == {"tests/test_a.py": ["test_new"],
                               "features/refund.feature": ["Late refund is rejected"]}


def test_parametrized_and_qualified_case_names_match():
    assert matches("test_x", "test_x")
    assert matches("test_x", "test_x[1]")
    assert matches("lateRefund", "lateRefund(int)[1]")
    assert matches("refund is rejected", "Refunds › refund is rejected")
    assert not matches("test_x", "test_x_other")


def test_every_new_test_failed_on_the_red_run(tmp_path):
    cases = read_junit([junit(tmp_path, [("tests.test_a", "test_new[1]", True), ("tests.test_a", "test_new[2]", True),
                                         ("Refunds", "Late refund is rejected", True)])])
    res = check(new_tests(DIFF), cases)
    assert res["red_before_green_all"] is True
    assert res["new_tests"] == 2


def test_a_case_that_passed_on_the_red_run_is_not_proved(tmp_path):
    cases = read_junit([junit(tmp_path, [("tests.test_a", "test_new[1]", True), ("tests.test_a", "test_new[2]", False)])])
    res = check({"tests/test_a.py": ["test_new"]}, cases)
    assert (res["red_before_green_all"], res["passed_on_red"]) == (False, ["tests/test_a.py::test_new"])


def test_a_new_test_without_red_evidence_is_not_proved():
    res = check({"tests/test_a.py": ["test_new"]}, [])
    assert (res["red_before_green_all"], res["no_red_evidence"]) == (False, ["tests/test_a.py::test_new"])


def test_same_name_in_another_file_does_not_count(tmp_path):
    cases = read_junit([junit(tmp_path, [("tests.test_a", "test_x", False), ("tests.test_b", "test_x", True)])])
    assert check({"tests/test_a.py": ["test_x"]}, cases)["red_before_green_all"] is False
    assert check({"tests/test_b.py": ["test_x"]}, cases)["red_before_green_all"] is True


def test_no_new_tests_is_a_pass():
    assert check({}, [])["red_before_green_all"] is True


def test_cli_on_a_git_repo(tmp_path, monkeypatch, capsys):
    def run(*args):
        subprocess.run(args, cwd=tmp_path, check=True, capture_output=True)

    run("git", "init", "-q", "-b", "main")
    run("git", "config", "user.email", "t@example.com")
    run("git", "config", "user.name", "t")
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    run("git", "add", ".")
    run("git", "commit", "-q", "-m", "base")
    run("git", "checkout", "-q", "-b", "feature")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("def test_new():\n    assert 1\n", encoding="utf-8")
    run("git", "add", ".")
    run("git", "commit", "-q", "-m", "test")
    monkeypatch.chdir(tmp_path)
    assert main(["--base", "main", "--config", "none.yaml"]) == 1
    assert "no red evidence: tests/test_a.py::test_new" in capsys.readouterr().out
    red = junit(tmp_path, [("tests.test_a", "test_new", True)])
    assert main(["--base", "main", "--config", "none.yaml", "--red", str(red)]) == 0
    assert main(["--base", "no-such-ref", "--config", "none.yaml"]) == 3
