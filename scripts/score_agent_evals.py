#!/usr/bin/env python3
"""Score the eval sets of AQEF's own agents (AQEF-007).

evals/<agent>/cases.yaml    cases with the expected state, and min_score
evals/<agent>/results.yaml  the states the agent gave, and the sha256 of the agent file it ran

A maintainer runs the agent in a fresh coding-agent session on the inputs only (--inputs),
and records its answers in results.yaml. No API calls. This script checks the results:
1. The results were made with the current agent file (the hash matches).
2. Every case has an answer.
3. The score (correct answers / cases) is at least min_score.

Usage:
  score_agent_evals.py                  check every eval set (check_kit.py also runs this)
  score_agent_evals.py --inputs AGENT   print the case inputs, without the expected answers
  score_agent_evals.py --hash AGENT     print the sha256 of the agent file, for results.yaml
"""
import argparse
import hashlib
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def agent_hash(root, agent):
    return hashlib.sha256((root / "aqef-kit" / "agents" / f"{agent}.md").read_bytes()).hexdigest()


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def check_agent_evals(root=ROOT):
    """Return (errors, scores). scores maps agent -> (correct, total)."""
    errors, scores = [], {}
    for cases_path in sorted((root / "evals").glob("*/cases.yaml")):
        agent = cases_path.parent.name
        rel = cases_path.parent.relative_to(root)
        if not (root / "aqef-kit" / "agents" / f"{agent}.md").is_file():
            errors.append(f"{rel}: no agent file aqef-kit/agents/{agent}.md")
            continue
        cases = load(cases_path)
        results_path = cases_path.parent / "results.yaml"
        if not results_path.is_file():
            errors.append(f"{rel}: no results.yaml. Run the eval set (evals/README.md)")
            continue
        results = load(results_path)
        if results.get("agent_sha256") != agent_hash(root, agent):
            errors.append(f"{rel}: aqef-kit/agents/{agent}.md changed after the last eval run. "
                          "Run the eval set again (evals/README.md)")
        outputs = results.get("outputs") or {}
        expected = {c["id"]: c["expect"] for c in cases.get("cases") or []}
        missing = sorted(set(expected) - set(outputs))
        if missing:
            errors.append(f"{rel}: no answer for {', '.join(missing)}")
        correct = sum(1 for cid, state in expected.items() if outputs.get(cid) == state)
        scores[agent] = (correct, len(expected))
        min_score = cases.get("min_score", 1.0)
        if expected and correct / len(expected) < min_score:
            wrong = [f"{cid} gave {outputs.get(cid)!r}, expected {state!r}"
                     for cid, state in expected.items() if outputs.get(cid) != state]
            errors.append(f"{rel}: score {correct}/{len(expected)} is below {min_score:.2f}: {'; '.join(wrong)}")
    return errors, scores


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score the eval sets of AQEF's own agents")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--inputs", metavar="AGENT", help="print the case inputs without the expected answers")
    parser.add_argument("--hash", metavar="AGENT", help="print the sha256 of the agent file")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.hash:
        print(agent_hash(root, args.hash))
        return 0
    if args.inputs:
        for case in load(root / "evals" / args.inputs / "cases.yaml").get("cases") or []:
            print(f"## {case['id']}\n{case['input']}")
        return 0
    errors, scores = check_agent_evals(root)
    for agent, (correct, total) in scores.items():
        print(f"{agent}: {correct}/{total}")
    for error in errors:
        print(f"FAIL {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
