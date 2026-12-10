#!/usr/bin/env python3
"""AQEF Traceability Bot.

Links the acceptance criteria of one spec to the tests that prove them, and finds untagged tests.

Input:
  - the spec: criteria are list items that start with a bold ID, for example
    `- **SPEC-142-AC1** ...` or `- **SPEC-207-AC1:** ...`
  - test files: tags as in taxonomy/tags.md (Gherkin, JUnit @Tag, pytest markers, Playwright tags)

A tag belongs to the test whose definition follows it (decorators, annotations, Gherkin tag lines)
or to the test definition line itself (Playwright `tag` option). Tags on `pytestmark`, a class,
a `describe` block or a Gherkin `Feature` apply to every later test in the file.
Tags must be literal. A tag built at run time (pytest.mark.req(case["req"])) counts as present,
but its value is not known, so it does not count for coverage.

Output: criteria_coverage, the matrix (criterion -> tests), untagged tests, unknown criteria,
the capabilities in the tags, and nfr_not_applicable from the spec front matter (approved at H1).

Exit codes: 0 clean, 1 violations (untagged test or unknown criterion), 3 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from testguard import DEFAULT_INCLUDE, TEST_DEF, is_test_file

CRITERION = re.compile(r"^\s*[-*]\s+\*\*([A-Z][\w.-]*-AC\d+):?\*\*", re.M)
TAG = re.compile(r"[@\"'](cap|req|nfr|level|risk|suite|defect|owner|quarantine):([\w.\-]+)")
PY_MARK_ARGS = re.compile(r"\bmark\.(cap|req|nfr|defect|owner|quarantine)\(([^)]*)\)")
PY_MARK_NAME = re.compile(r"\bmark\.(level|risk|suite)_(\w+)")
LITERAL_ARGS = re.compile(r"""^\s*(["'][^"']*["']\s*,?\s*)+$""")
QUOTED = re.compile(r"""["']([^"']*)["']""")
GHERKIN = re.compile(r"^\s*(Feature|Rule|Scenario( Outline)?|Example):")
CLASS = re.compile(r"^\s*(\w+\s+)*class\s+\w+")
SCOPE = re.compile(r"^\s*pytestmark\b|^\s*Feature:|\bdescribe\s*\(")
NAME = re.compile(
    r"def\s+(test\w*)\s*\("
    r"|func\s+(Test\w*)\s*\("
    r"|(?:^|[^.\w])(?:it|test)(?:\.each\([^)]*\))?\s*\(\s*(['\"`])(.+?)\3"
    r"|Scenario(?: Outline)?:\s*(.+?)\s*$"
    r"|\b(?:void|fun|Task)\s+`?([^`(\s]+)`?\s*\(",
    re.M,
)


def criteria(spec_text):
    return list(dict.fromkeys(CRITERION.findall(spec_text)))


def front_matter(text):
    import yaml

    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    return (yaml.safe_load(parts[1]) or {}) if len(parts) == 3 else {}


def tags_in(lines):
    """Return ({kind: set(values)}, {kinds set at run time}) for some lines."""
    found, dynamic = {}, set()
    for line in lines:
        for kind, value in TAG.findall(line):
            found.setdefault(kind, set()).add(value)
        for kind, args in PY_MARK_ARGS.findall(line):
            if LITERAL_ARGS.match(args):
                found.setdefault(kind, set()).update(QUOTED.findall(args))
            else:
                dynamic.add(kind)
        for kind, value in PY_MARK_NAME.findall(line):
            found.setdefault(kind, set()).add(value)
    return found, dynamic


def header_end(lines, i):
    """Last line of the test definition that starts at line i."""
    if GHERKIN.match(lines[i]):
        return i
    for j in range(i, min(i + 5, len(lines))):
        line = lines[j].rstrip()
        if line.endswith(":") or "{" in line or "=>" in line:
            return j
    return i


def scope_end(lines, i):
    """Last line of a file-level tag holder (pytestmark list, describe options) that starts at line i."""
    if CLASS.match(lines[i]) or GHERKIN.match(lines[i]):
        return i
    balance = 0
    for j in range(i, min(i + 10, len(lines))):
        balance += sum(lines[j].count(c) for c in "([{") - sum(lines[j].count(c) for c in ")]}")
        if balance <= 0 or "=>" in lines[j]:
            return j
    return i


def test_name(header):
    match = NAME.search("\n".join(header))
    if not match:
        return None
    return next(g for g in (match.group(1), match.group(2), match.group(4), match.group(5), match.group(6)) if g)


def find_tests(text):
    """List the tests in one file: [{"name", "line", "tags", "dynamic"}]."""
    lines = text.splitlines()
    file_tags, file_dynamic, tests, start = {}, set(), [], 0
    for i, line in enumerate(lines):
        if i < start or not TEST_DEF.search(line):
            continue
        end = header_end(lines, i)
        chunk_start = start
        for k in range(start, i):
            if SCOPE.search(lines[k]) or CLASS.match(lines[k]):
                last = scope_end(lines, k)
                found, dynamic = tags_in(lines[start:last + 1])
                for kind, values in found.items():
                    file_tags.setdefault(kind, set()).update(values)
                file_dynamic |= dynamic
                chunk_start = max(chunk_start, last + 1)
        found, dynamic = tags_in(lines[chunk_start:end + 1])
        tags = {kind: set(values) for kind, values in file_tags.items()}
        for kind, values in found.items():
            tags.setdefault(kind, set()).update(values)
        tests.append({"name": test_name(lines[i:end + 4]) or f"line {i + 1}", "line": i + 1,
                      "tags": tags, "dynamic": file_dynamic | dynamic})
        start = end + 1
    return tests


def missing_tags(test):
    have = set(test["tags"]) | test["dynamic"]
    missing = [kind for kind in ("cap", "level") if kind not in have]
    if "req" not in have and "nfr" not in have:
        missing.append("req or nfr")
    return missing


def trace(spec_text, test_files):
    """test_files: {path: text}. Pure: no file access."""
    crits = criteria(spec_text)
    if not crits:
        raise ValueError("no acceptance criteria found: start each criterion with a bold ID, for example - **SPEC-1-AC1**")
    prefix = crits[0].rsplit("-AC", 1)[0]
    matrix = {c: [] for c in crits}
    untagged, unknown, dynamic, caps = [], [], [], set()
    for path in sorted(test_files):
        for t in find_tests(test_files[path]):
            test_id = f"{path}::{t['name']}"
            missing = missing_tags(t)
            if missing:
                untagged.append({"test": test_id, "line": t["line"], "missing": missing})
            if "req" in t["dynamic"]:
                dynamic.append(test_id)
            reqs = {r for r in t["tags"].get("req", ()) if r.startswith(prefix + "-AC")}
            for req in sorted(reqs):
                if req in matrix:
                    matrix[req].append(test_id)
                else:
                    unknown.append({"test": test_id, "req": req})
            if reqs or (t["tags"].get("nfr") and not t["tags"].get("req")):
                caps |= t["tags"].get("cap", set())
    covered = sum(1 for tests in matrix.values() if tests)
    fm = front_matter(spec_text)
    return {"feature": fm.get("id") or prefix,
            "criteria_coverage": round(covered / len(crits), 4),
            "criteria": len(crits), "covered": covered,
            "matrix": matrix, "untagged": untagged, "unknown_criteria": unknown,
            "dynamic_req_tags": dynamic, "capabilities": sorted(caps),
            "nfr_not_applicable": fm.get("nfr_not_applicable") or {}}


def collect(paths, include):
    files = {}
    for root in paths:
        root = Path(root)
        candidates = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
        for p in candidates:
            rel = p.as_posix()
            if is_test_file(rel, include):
                try:
                    files[rel] = p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description="AQEF Traceability Bot")
    parser.add_argument("--spec", required=True, help="specs/<feature>/spec.md")
    parser.add_argument("--tests", nargs="+", required=True, help="test files or folders")
    parser.add_argument("--config", default=".aqef/config.yaml")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        import yaml

        config = {}
        if Path(args.config).exists():
            config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
        include = (config.get("test_guard") or {}).get("include") or DEFAULT_INCLUDE
        res = trace(Path(args.spec).read_text(encoding="utf-8"), collect(args.tests, include))
    except Exception as exc:  # noqa: BLE001 - any input problem is exit 3, never a silent pass
        print(f"AQEF traceability: ERROR\n  - {exc}")
        return 3
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"AQEF traceability: {res['feature']}: {res['covered']} of {res['criteria']} criteria have a test "
              f"(coverage {res['criteria_coverage']:.2f})")
        for crit, tests in res["matrix"].items():
            print(f"  {crit}: {len(tests)} test(s)" + ("" if tests else "  <- no test"))
        for u in res["untagged"]:
            print(f"  untagged: {u['test']} (line {u['line']}): missing {', '.join(u['missing'])}")
        for u in res["unknown_criteria"]:
            print(f"  unknown criterion: {u['test']} tags {u['req']}, which is not in the spec")
        for t in res["dynamic_req_tags"]:
            print(f"  note: {t} sets @req at run time; it is not counted for coverage")
    return 1 if res["untagged"] or res["unknown_criteria"] else 0


if __name__ == "__main__":
    sys.exit(main())
