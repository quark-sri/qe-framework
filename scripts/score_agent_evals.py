#!/usr/bin/env python3
"""Score the eval sets of AQEF's own agents (AQEF-007).

evals/<agent>/cases.yaml    cases with the expected state, the config sections the agent reads, and min_score
evals/<agent>/results.yaml  the answers the agent gave, and the hash of the instructions it ran with

A maintainer runs the agent in a fresh coding-agent session on the inputs only (--inputs),
and records its answers in results.yaml. No API calls. This script checks the results:
1. The results were made with the current agent file, case file and the config sections listed
   in cases.yaml (the hash matches).
2. Every case has an answer: a state, and whether the agent sends it to a human (to_human).
3. The score (correct answers / cases) is at least min_score. An answer is correct when the state
   matches and, for a case with must_go_to_human, to_human is true.

Usage:
  score_agent_evals.py                  check every eval set (check_kit.py also runs this)
  score_agent_evals.py --inputs AGENT   print the case inputs, without the expected answers
  score_agent_evals.py --hash AGENT     print the instructions hash, for results.yaml
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def instructions_hash(root, agent):
    """sha256 of the agent file, the case file, and the config sections that cases.yaml lists under `config`."""
    cases_path = root / "evals" / agent / "cases.yaml"
    sections = load(cases_path).get("config") or []
    config = load(root / "aqef-kit" / ".aqef" / "config.yaml") if sections else {}
    digest = hashlib.sha256((root / "aqef-kit" / "agents" / f"{agent}.md").read_bytes())
    digest.update(cases_path.read_bytes())
    digest.update(json.dumps({s: config.get(s) for s in sections}, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def is_correct(case, answer):
    if not isinstance(answer, dict) or answer.get("state") != case["expect"]:
        return False
    return answer.get("to_human") is True or not case.get("must_go_to_human")


def describe(answer):
    if not isinstance(answer, dict):
        return repr(answer)
    return f"{answer.get('state')!r}{', to a human' if answer.get('to_human') else ', alone'}"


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
        if results.get("instructions_sha256") != instructions_hash(root, agent):
            errors.append(f"{rel}: aqef-kit/agents/{agent}.md, its config sections or the case list changed "
                          "after the last eval run. Run the eval set again (evals/README.md)")
        outputs = results.get("outputs") or {}
        expected = {c["id"]: c for c in cases.get("cases") or []}
        missing = sorted(set(expected) - set(outputs))
        if missing:
            errors.append(f"{rel}: no answer for {', '.join(missing)}")
        wrong = [cid for cid, case in expected.items() if not is_correct(case, outputs.get(cid))]
        correct = len(expected) - len(wrong)
        scores[agent] = (correct, len(expected))
        min_score = cases.get("min_score", 1.0)
        if expected and correct / len(expected) < min_score:
            details = [f"{cid} gave {describe(outputs.get(cid))}, expected {expected[cid]['expect']!r}"
                       f"{', to a human' if expected[cid].get('must_go_to_human') else ''}" for cid in wrong]
            errors.append(f"{rel}: score {correct}/{len(expected)} is below {min_score:.2f}: {'; '.join(details)}")
    return errors, scores


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score the eval sets of AQEF's own agents")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--inputs", metavar="AGENT", help="print the case inputs without the expected answers")
    parser.add_argument("--hash", metavar="AGENT", help="print the sha256 of the agent file")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.hash:
        print(instructions_hash(root, args.hash))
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
