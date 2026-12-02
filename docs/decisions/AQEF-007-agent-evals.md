---
id: AQEF-007
title: "A change to an AQEF agent file needs a new eval run of that agent"
status: accepted
scope: phase
date: 2026-12-02
supersedes: []
applies_to:
  - evals/README.md
  - scripts/score_agent_evals.py
retired_wording: []
---

# AQEF-007: Agent evals gate agent changes

## Decision

1. An AQEF agent with an eval set (`evals/<agent>/cases.yaml`) cannot change without a new eval run. The results file records a hash of the agent file, the case file, and the config sections that the agent reads (`config` in `cases.yaml`). `scripts/check_kit.py` fails in CI when the hash does not match, when a case has no answer, or when the score is below the set's `min_score`. A case is right only when the state is right and, if the case must go to a human, the agent sends it to a human.
2. A maintainer runs the eval set in a fresh coding-agent session, on the inputs only. No API calls (AQEF-001).
3. The first eval set is for `failure-triage`. Other agents get eval sets only when this one has caught a real problem or a pilot asks.
4. A failed case is fixed in the agent file, not in the case. A case changes only when it is wrong, with the reason in the PR.

## Why

- AQEF's agents are prompts. A prompt change can make an agent worse with no failing test. AQEF-003 asks for evals of AQEF's own agents.
- `failure-triage` acts alone above its confidence bars, so a worse prompt can close real defects as noise.
- A hash check is a fact that CI can check without model access. The score itself comes from a session run, which CI cannot repeat.

## Consequences

- Each change to `aqef-kit/agents/failure-triage.md` costs one eval run in a session (about 10 minutes).
- CI trusts the recorded answers. A person could write answers without a run. Code review of `evals/` is the control, as for any test change.
- One run per change does not measure variance. The set is small (16 cases), so the score is a smoke check, not a calibrated accuracy.

## Revisit when

- The eval set misses a triage problem that a person finds in a record: add cases.
- Runs take too long, or the owner allows API automation in a later phase: run the set in CI.

## History

- 2026-11-29: Proposed (v0.5 plan).
- 2026-12-01: Accepted by the owner.
- 2026-12-02: The hash also covers the case file and the config sections that the agent reads. Cases can require routing to a human. Approved by the owner.
