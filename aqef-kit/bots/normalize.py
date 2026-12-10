#!/usr/bin/env python3
"""AQEF Results Normalizer.

Converts JUnit XML into result records (schemas/test-result.schema.json), one JSON object per line.
The triage skill and the failure-triage agent read these records instead of raw logs.

Each JUnit test case is matched to its test in the source, as in the red-before-green check, and
gets that test's tags (capability, requirements, level, NFR, risk, suite, defect, owner, quarantine).
Tags in the JUnit XML are added too: properties named "tag" with a value such as "req:SPEC-1-AC2".
Use them for tags set at run time, which the source does not show (pytest hook in bots/README.md).
Risk comes from the @risk tag, or else from the tier of the capability.

error_signature is the failure type and the first line of the message, with numbers removed, so
that the same fault in different runs gets the same signature.

A test case that cannot be normalized (no source test, or tags that do not match the schema) is
listed. Exit codes: 0 all failed cases normalized, 1 a failed case could not be normalized (triage
would not see it), 3 bad input.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET  # nosec B405 - the results come from your own CI
from pathlib import Path

from gatekeeper import SCHEMAS
from metrics import capability_info
from redgreen import matches
from testguard import DEFAULT_INCLUDE
from traceability import collect, find_tests

NUMBER = re.compile(r"0x[0-9a-fA-F]+|\d+")
STATUS = (("failure", "failed"), ("error", "broken"), ("skipped", "skipped"))


def source_tests(test_files):
    """[(path, name, tags)] for every test in the source files."""
    return [(path, t["name"], t["tags"]) for path, text in sorted(test_files.items()) for t in find_tests(text)]


def find_source(case_name, where, tests):
    found = [t for t in tests if matches(t[1], case_name)]
    in_file = [t for t in found if Path(t[0]).name.split(".")[0] in where]
    found = in_file or found
    return found[0] if len(found) == 1 else None


def junit_tags(case):
    tags = {}
    for prop in case.iter("property"):
        kind, _, value = (prop.get("value") or "").partition(":")
        if prop.get("name") == "tag" and value:
            tags.setdefault(kind, set()).add(value)
    return tags


def reason(error):
    if error.validator == "anyOf":
        return "no @req and no @nfr tag"
    return f"{'.'.join(str(p) for p in error.absolute_path) or 'record'}: {error.message[:200]}"


def one(tags, kind):
    values = sorted(tags.get(kind, ()))
    return values[0] if values else None


def record(case, source, capabilities, run):
    path, _, tags = source
    name = case.get("name", "")
    status, detail = "passed", None
    for child, label in STATUS:
        detail = case.find(child)
        if detail is not None:
            status = label
            break
    rec = {"schema_version": 1, **run, "test_id": f"{path}::{name}", "title": name,
           "level": one(tags, "level"), "capability": one(tags, "cap"),
           "requirements": sorted(tags.get("req", ())), "status": status,
           "duration_ms": int(float(case.get("time") or 0) * 1000)}
    cap = capabilities.get(rec["capability"] or "", {})
    rec["risk"] = one(tags, "risk") or cap.get("tier")
    for key, kind in (("nfr", "nfr"), ("owner", "owner")):
        if one(tags, kind):
            rec[key] = one(tags, kind)
    for key, kind in (("suite", "suite"), ("defects", "defect")):
        if tags.get(kind):
            rec[key] = sorted(tags[kind])
    if tags.get("quarantine"):
        rec["quarantined"] = True
    if status in ("failed", "broken"):
        message = (detail.get("message") or detail.text or "").strip()
        first = message.splitlines()[0][:500] if message else ""
        rec["error_message"] = message[:2000] or None
        rec["error_signature"] = NUMBER.sub("N", f"{detail.get('type') or ''} {first}".strip()) or None
    return rec


def normalize(junit_roots, test_files, capabilities, run, validator=None):
    """Pure apart from the validator. Returns (records, not normalized)."""
    tests = source_tests(test_files)
    records, skipped, seen = [], [], {}
    for root in junit_roots:
        for case in root.iter("testcase"):
            name = case.get("name", "")
            where = f"{case.get('classname', '')} {case.get('file', '')}"
            failed = case.find("failure") is not None or case.find("error") is not None
            source, extra = find_source(name, where, tests), junit_tags(case)
            if source is None and extra:
                source = (case.get("classname", ""), name, {})
            if source is not None and extra:
                merged = {kind: set(values) for kind, values in source[2].items()}
                for kind, values in extra.items():
                    merged.setdefault(kind, set()).update(values)
                source = (source[0], source[1], merged)
            if source is None:
                skipped.append({"case": f"{case.get('classname', '')}::{name}", "failed": failed,
                                "reason": "no single test in the source has this name"})
                continue
            rec = record(case, source, capabilities, run)
            seen[rec["test_id"]] = seen.get(rec["test_id"], -1) + 1
            if seen[rec["test_id"]]:
                rec["retry_index"] = seen[rec["test_id"]]
            errors = list(validator.iter_errors(rec)) if validator else []
            if errors:
                skipped.append({"case": rec["test_id"], "failed": failed,
                                "reason": f"tags do not match the result schema: {reason(errors[0])}"})
                continue
            records.append(rec)
    return records, skipped


def main(argv=None):
    parser = argparse.ArgumentParser(description="AQEF Results Normalizer")
    parser.add_argument("--results", nargs="+", required=True, help="JUnit XML files")
    parser.add_argument("--tests", nargs="+", required=True, help="test files or folders")
    parser.add_argument("--capabilities", default="domain/capabilities")
    parser.add_argument("--config", default=".aqef/config.yaml")
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "local"))
    parser.add_argument("--env", default="ci")
    parser.add_argument("--build", default=os.environ.get("GITHUB_RUN_NUMBER", "local"))
    parser.add_argument("--commit", default=os.environ.get("GITHUB_SHA"))
    parser.add_argument("--out", required=True, help="results file, one JSON record per line")
    args = parser.parse_args(argv)
    try:
        import yaml
        from jsonschema import Draft202012Validator

        config = {}
        if Path(args.config).exists():
            config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
        include = (config.get("test_guard") or {}).get("include") or DEFAULT_INCLUDE
        schema = json.loads((SCHEMAS / "test-result.schema.json").read_text(encoding="utf-8"))
        run = {"run_id": args.run_id, "env": args.env, "build": args.build}
        if args.commit:
            run["commit"] = args.commit
        roots = [ET.parse(p).getroot() for p in args.results]  # nosec B314
        records, skipped = normalize(roots, collect(args.tests, include), capability_info(args.capabilities),
                                     run, Draft202012Validator(schema))
    except Exception as exc:  # noqa: BLE001 - any input problem is exit 3, never a silent pass
        print(f"AQEF normalizer: ERROR\n  - {exc}")
        return 3
    Path(args.out).write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    failed = [s for s in skipped if s["failed"]]
    print(f"AQEF normalizer: {len(records)} result(s) written to {args.out}, {len(skipped)} not normalized "
          f"({len(failed)} failed)")
    for s in skipped:
        print(f"  {'FAILED, not normalized' if s['failed'] else 'not normalized'}: {s['case']}: {s['reason']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
