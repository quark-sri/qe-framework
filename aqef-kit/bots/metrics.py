#!/usr/bin/env python3
"""AQEF metrics assembler.

Writes the metrics file for the Quality Gatekeeper from the outputs of the other bots, so that no
agent and no person writes the required metrics by hand (AQEF-002).

  criteria_coverage, feature, nfr_not_applicable   Traceability Bot (--trace, its --json output)
  red_before_green_all                             red-before-green check (--redgreen)
  test_guard_violations, test_guard_waived         Test Guard (--testguard)
  tier, ai_feature                                 the capability files of the capabilities in the test tags
  new_product_defects                              triage records (--triage) and the CI test results (--results)

new_product_defects counts the triage records whose state (or human_state, when set) is
product_defect_new. When the CI test results have failures and no triage folder is given, the
metric is left out: the failures are not triaged yet, and the gatekeeper fails closed.

Optional metrics (mutation_score, seeded_fault_detection, flake_rate, ui_share, nfr_results, eval,
panel_result, ...) come from your own tools in --extra JSON files. An extra file cannot set a
metric that a bot owns.

Exit codes: 0 metrics written, 3 bad input.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET  # nosec B405 - the results come from your own CI
from pathlib import Path

from gatekeeper import SCHEMAS, InputError, validate
from traceability import front_matter

OWNED = {"schema_version", "feature", "tier", "ai_feature", "criteria_coverage", "red_before_green_all",
         "test_guard_violations", "test_guard_waived", "new_product_defects", "nfr_not_applicable"}


def capability_info(capability_dir):
    """{name: front matter} for each capability file (id cap.<name>)."""
    info = {}
    for path in sorted(Path(capability_dir).glob("*.md")):
        fm = front_matter(path.read_text(encoding="utf-8"))
        if str(fm.get("id", "")).startswith("cap."):
            info[fm["id"][4:]] = fm
    return info


def failures(result_files):
    total = 0
    for path in result_files:
        for case in ET.parse(path).getroot().iter("testcase"):  # nosec B314
            total += case.find("failure") is not None or case.find("error") is not None
    return total


def new_defects(triage_dirs):
    count = 0
    for folder in triage_dirs:
        for path in sorted(Path(folder).glob("*.md")):
            fm = front_matter(path.read_text(encoding="utf-8"))
            if (fm.get("human_state") or fm.get("state")) == "product_defect_new":
                count += 1
    return count


def assemble(trace, redgreen, testguard, capabilities, failed=None, defects=None, extras=()):
    """Pure. failed: failed tests in the CI results, or None. defects: from triage, or None."""
    caps = [capabilities.get(name) for name in trace["capabilities"]]
    unknown = [name for name, cap in zip(trace["capabilities"], caps) if cap is None]
    if not caps:
        raise InputError("no capability: no test that covers this spec has a @cap tag")
    if unknown:
        raise InputError(f"unknown capability: {', '.join(unknown)} (no file in domain/capabilities/)")
    tiers = sorted(str(cap.get("tier", "")) for cap in caps)
    if not all(t.startswith("t") and t[1:].isdigit() for t in tiers):
        raise InputError(f"a capability has no valid tier: {tiers}")
    metrics = {"schema_version": 1, "feature": trace["feature"], "tier": tiers[0]}
    if any(cap.get("ai_feature") is True for cap in caps):
        metrics["ai_feature"] = True
    metrics["criteria_coverage"] = trace["criteria_coverage"]
    metrics["red_before_green_all"] = redgreen["red_before_green_all"]
    metrics["test_guard_violations"] = testguard["test_guard_violations"]
    metrics["test_guard_waived"] = testguard.get("test_guard_waived", 0)
    if defects is not None:
        metrics["new_product_defects"] = defects
    elif failed == 0:
        metrics["new_product_defects"] = 0
    if trace.get("nfr_not_applicable"):
        metrics["nfr_not_applicable"] = trace["nfr_not_applicable"]
    for extra in extras:
        clash = sorted(OWNED & set(extra))
        if clash:
            raise InputError(f"an extra file sets {', '.join(clash)}; only the bots set these")
        metrics.update(extra)
    return metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description="AQEF metrics assembler")
    parser.add_argument("--trace", required=True, help="Traceability Bot output (--json)")
    parser.add_argument("--redgreen", required=True, help="red-before-green check output (--json)")
    parser.add_argument("--testguard", required=True, help="Test Guard output (--json)")
    parser.add_argument("--capabilities", default="domain/capabilities")
    parser.add_argument("--results", nargs="*", default=[], help="JUnit XML of the CI test run")
    parser.add_argument("--triage", nargs="*", default=None, help="triage/<run-id>/ folders of this change")
    parser.add_argument("--extra", nargs="*", default=[], help="JSON files with optional metrics")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        def load(path):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        metrics = assemble(load(args.trace), load(args.redgreen), load(args.testguard),
                           capability_info(args.capabilities),
                           failed=failures(args.results) if args.results else None,
                           defects=new_defects(args.triage) if args.triage is not None else None,
                           extras=[load(p) for p in args.extra])
        validate(metrics, "metrics.schema.json", "assembled metrics", SCHEMAS)
    except Exception as exc:  # noqa: BLE001 - any input problem is exit 3, never a silent pass
        print(f"AQEF metrics: ERROR\n  - {exc}")
        return 3
    Path(args.out).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"AQEF metrics: wrote {args.out}")
    if "new_product_defects" not in metrics:
        print("  new_product_defects is missing: triage the failed tests first. The gatekeeper fails closed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
