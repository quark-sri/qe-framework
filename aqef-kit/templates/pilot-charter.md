---
team: <team name>
start: <YYYY-MM-DD>
end: <YYYY-MM-DD>            # 2 sprints
aqef_version: <x.y.z>
target_level: <1 or 2>
---

# AQEF pilot charter: <team name>

One page. Fill it in before the pilot starts, and agree it with the people below. See `docs/pilot.md` in the AQEF repo.

## Why we pilot
- <The problem we want AQEF to solve, in one line. For example: "Agent-written PRs merge with weak tests.">

## Scope
| Item | Value |
| --- | --- |
| Repo | <repo> |
| Capabilities in scope (with tier) | <capability: t1>, <capability: t2> |
| Out of scope | <old code, other teams' services> |
| Coding agent | <Claude Code, Codex, Cursor, Copilot> |
| CI | <GitHub Actions, GitLab CI> |

## People
| Role | Person | Gates |
| --- | --- | --- |
| Pilot owner | <name> | Runs the pilot, fills the scorecard |
| Spec approver | <name> | H1 |
| Test reviewer | <name> | H3 (must not be the author of the tests) |
| Triage rota | <names> | H5 |
| Code owner of `.aqef/` | <name> | Waivers, thresholds |

## Before day 1
- [ ] `python bots/doctor.py --tests <test folders>` shows Level 1 setup complete (and Level 2, if that is the target).
- [ ] The code host settings in the doctor's "Check by hand" list are done.
- [ ] Baseline for the scope, from the last 2 sprints: escaped defects, flaky tests, median PR review time.

## Exit criteria
- [ ] The exit criteria of the target level in `docs/core.md` are met.
- [ ] A scorecard (`templates/scorecard.md`) for each sprint.
- [ ] A decision: continue, change or stop, with the reasons.

## Gate decision log

One row per PR that the gate ran on. "Right?" is the team's judgement after the PR merged or was closed: was the decision the one a careful reviewer would make?

| PR | Feature | Tier | Decision | Reasons (short) | Right? (yes / too strict / too lenient) | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| <#123> | <SPEC-1> | <t2> | <PASS / FOLLOW_UP / FAIL / ESCALATE> | <from the job summary> | <yes> | <what a human found> |

## Result
- <Filled in at the end: what worked, what did not, the threshold changes we propose.>
