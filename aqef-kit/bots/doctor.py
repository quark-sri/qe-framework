#!/usr/bin/env python3
"""AQEF doctor: what your repo still needs for maturity Level 1 and Level 2 (docs/core.md).

It checks the setup only. You reach a level when you meet its exit criteria over a sprint.

Run it in the root of your repo, after you copy the kit. It only reads files and blocks nothing.
It cannot see code host settings (for example "Require review from Code Owners", or the reviewers
of the human gate environment). It lists them as manual checks.

Exit code: always 0, unless the input cannot be read (3).
"""
import argparse
import sys
from pathlib import Path

from gatekeeper import SCHEMAS, InputError, validate
from metrics import capability_info
from testguard import DEFAULT_INCLUDE
from traceability import collect, criteria, find_tests, missing_tags

CI_FILES = [".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml", "bitbucket-pipelines.yml"]
CODEOWNERS = [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS", ".gitlab/CODEOWNERS"]
MANUAL = [
    "Code host: turn on \"Require review from Code Owners\" for the main branch (Level 1)",
    "Code host: make the gate a required check; for ESCALATE, add the H3 reviewers to the human gate environment (Level 2)",
]


def ci_text(root):
    files = sorted((root / ".github" / "workflows").glob("*.y*ml")) + [root / f for f in CI_FILES]
    return "\n".join(f.read_text(encoding="utf-8") for f in files if f.is_file())


def check(root, test_dirs):
    """List of (level, ok, item, fix). Pure apart from reading files under root."""
    import yaml

    out = []

    def add(level, ok, item, fix):
        out.append((level, bool(ok), item, fix))

    cfg_path = root / ".aqef" / "config.yaml"
    config = {}
    if cfg_path.is_file():
        try:
            config = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            validate(config, "config.schema.json", ".aqef/config.yaml", SCHEMAS)
            add(1, True, "Config .aqef/config.yaml is valid", "")
        except (InputError, yaml.YAMLError) as exc:
            add(1, False, "Config .aqef/config.yaml is valid", f"fix the config: {str(exc)[:200]}")
    else:
        add(1, False, "Config .aqef/config.yaml exists", "copy .aqef/ from the kit (README quick start)")
    paths = config.get("paths") or {}

    owners = next((root / p for p in CODEOWNERS if (root / p).is_file()), None)
    owned = owners and any(line.split()[:1] in (["/.aqef/"], [".aqef/"], ["/.aqef"])
                           for line in owners.read_text(encoding="utf-8").splitlines())
    add(1, owned, "CODEOWNERS owns .aqef/ (waivers and thresholds)", "copy templates/CODEOWNERS.example to .github/CODEOWNERS")

    agents = root / "AGENTS.md"
    add(1, agents.is_file() and "# Quality engineering (AQEF)" in agents.read_text(encoding="utf-8"),
        "AGENTS.md has the AQEF section", "run step 3 of the README quick start")

    tiers = set((config.get("tiers") or {}).keys())
    cap_dir = root / paths.get("domain_kb", "domain/").rstrip("/") / "capabilities"
    caps = capability_info(cap_dir) if cap_dir.is_dir() else {}
    bad = sorted(name for name, fm in caps.items() if str(fm.get("tier")) not in tiers)
    add(1, caps and not bad, f"Capabilities have a tier from the config ({len(caps)} found)",
        f"set a tier on: {', '.join(bad)}" if bad else "add your top 5 capabilities to domain/capabilities/")

    include = (config.get("test_guard") or {}).get("include") or DEFAULT_INCLUDE
    files = collect([root / d for d in test_dirs if (root / d).exists()], include)
    tests = [(path, t) for path, text in files.items() for t in find_tests(text)]
    untagged = [f"{Path(path).relative_to(root).as_posix()}::{t['name']}" for path, t in tests if missing_tags(t)]
    add(1, tests and not untagged, f"Tests have @cap, @level and @req or @nfr ({len(tests)} tests, {len(untagged)} untagged)",
        f"tag {untagged[0]} and {len(untagged) - 1} more (taxonomy/tags.md)" if untagged
        else f"no tests found in {', '.join(test_dirs)}: pass --tests")

    ci = ci_text(root)
    add(1, "testguard.py" in ci or "pr-gate.sh" in ci, "The Test Guard runs in CI",
        "copy ci/github-actions.yml to .github/workflows/aqef.yml (it runs the Test Guard too)")
    add(2, "pr-gate.sh" in ci, "The PR gate runs in CI (all required metrics from bots)",
        "copy ci/github-actions.yml, or call bots/pr-gate.sh from your CI")

    spec_root = root / paths.get("specs", "specs/").rstrip("/")
    specs = sorted(spec_root.glob("*/spec.md"))
    no_ids = [s.parent.name for s in specs if not criteria(s.read_text(encoding="utf-8"))]
    add(2, specs and not no_ids, f"Specs have criterion IDs ({len(specs)} specs)",
        f"start each criterion with a bold ID (- **SPEC-1-AC1**) in: {', '.join(no_ids)}" if no_ids
        else "write specs in specs/<feature>/spec.md")
    no_red = [s.parent.name for s in specs if not list((s.parent / "runs").glob("*red*.xml"))]
    add(2, specs and not no_red, "Specs have a red run as JUnit XML",
        f"save the red run in specs/<feature>/runs/ for: {', '.join(no_red)}" if no_red
        else "save the red run of each spec in specs/<feature>/runs/")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="AQEF doctor: what your repo needs for Level 1 and Level 2")
    parser.add_argument("--root", default=".", help="root of your repo")
    parser.add_argument("--tests", nargs="+", default=["tests"], help="test folders")
    args = parser.parse_args(argv)
    try:
        results = check(Path(args.root), args.tests)
    except Exception as exc:  # noqa: BLE001
        print(f"AQEF doctor: ERROR\n  - {exc}")
        return 3
    for level in (1, 2):
        rows = [r for r in results if r[0] == level]
        ready = all(r[1] for r in rows)
        print(f"Level {level} setup: {'complete' if ready else 'not complete'}")
        for _, ok, item, fix in rows:
            print(f"  [{'x' if ok else ' '}] {item}" + ("" if ok else f"\n        fix: {fix}"))
    print("Check by hand:")  # code host settings are not in the repo
    for item in MANUAL:
        print(f"  [ ] {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
