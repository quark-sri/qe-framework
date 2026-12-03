#!/usr/bin/env python3
"""AQEF red-before-green check.

Each new test in a pull request must fail first, on the missing or broken behaviour (principle
P4). The proof is the JUnit XML of the red run, saved in specs/<feature>/runs/. Every common runner
writes JUnit XML: pytest --junitxml, Maven Surefire, Gradle, Playwright, Jest (jest-junit), Go
(go-junit-report) and Cucumber.

A new test is a test definition that the diff adds and does not only move. Its red evidence is a
test case with the same name in a red-run file (parametrized cases count: test_x[1], test_x(1)).
The test is proved when every matching case failed or had an error.

Output: red_before_green_all, and the new tests that passed on the red run or have no red evidence.
Exit codes: 0 all proved (or no new tests), 1 not proved, 3 bad input.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET  # nosec B405 - the red-run files come from your own CI or repo
from pathlib import Path

from testguard import DEFAULT_INCLUDE, git, is_test_file, parse_diff
from traceability import tests_in_file


def new_tests(diff_text, include=None):
    """{path: [names]} of tests that the diff adds. Pure: no git, no files."""
    include = include or DEFAULT_INCLUDE
    found = {}
    for path, (removed, added) in parse_diff(diff_text).items():
        if not path or not is_test_file(path, include):
            continue
        gone = {t["name"] for t in tests_in_file("\n".join(removed))}
        names = [t["name"] for t in tests_in_file("\n".join(added)) if t["name"] not in gone]
        if names:
            found[path] = names
    return found


def read_junit(paths):
    """List of (name, where, failed) for each test case in the JUnit XML files."""
    cases = []
    for path in paths:
        root = ET.parse(path).getroot()  # nosec B314
        for case in root.iter("testcase"):
            failed = case.find("failure") is not None or case.find("error") is not None
            where = f"{case.get('classname', '')} {case.get('file', '')}"
            cases.append((case.get("name", ""), where, failed))
    return cases


def matches(name, case_name):
    return (case_name == name or case_name.startswith((name + "[", name + "("))
            or case_name.endswith((" " + name, "." + name)))


def check(tests, cases):
    """tests: {path: [names]}; cases: from read_junit. Pure."""
    proved, passed, missing = [], [], []
    for path, names in sorted(tests.items()):
        stem = Path(path).name.split(".")[0]
        for name in names:
            found = [c for c in cases if matches(name, c[0])]
            in_file = [c for c in found if stem in c[1]]
            found = in_file or found
            test_id = f"{path}::{name}"
            if not found:
                missing.append(test_id)
            elif all(c[2] for c in found):
                proved.append(test_id)
            else:
                passed.append(test_id)
    return {"new_tests": len(proved) + len(passed) + len(missing),
            "red_before_green_all": not passed and not missing,
            "proved": proved, "passed_on_red": passed, "no_red_evidence": missing}


def main(argv=None):
    parser = argparse.ArgumentParser(description="AQEF red-before-green check")
    parser.add_argument("--base", required=True, help="base ref, for example origin/main")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--red", nargs="*", default=[], help="JUnit XML files of the red runs")
    parser.add_argument("--config", default=".aqef/config.yaml")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        import yaml

        config = {}
        if Path(args.config).exists():
            config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
        include = (config.get("test_guard") or {}).get("include") or DEFAULT_INCLUDE
        diff = git("diff", "--unified=0", "--find-renames", "--diff-filter=AMR", f"{args.base}...{args.head}")
        res = check(new_tests(diff, include), read_junit(args.red))
    except Exception as exc:  # noqa: BLE001 - any input problem is exit 3, never a silent pass
        print(f"AQEF red-before-green: ERROR\n  - {exc}")
        return 3
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"AQEF red-before-green: {len(res['proved'])} of {res['new_tests']} new test(s) failed first")
        for t in res["passed_on_red"]:
            print(f"  passed on the red run: {t}")
        for t in res["no_red_evidence"]:
            print(f"  no red evidence: {t}")
    return 0 if res["red_before_green_all"] else 1


if __name__ == "__main__":
    sys.exit(main())
