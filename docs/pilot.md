# Running an AQEF pilot

A pilot is one team using AQEF on real work for 2 sprints. Its goal is to learn if AQEF catches real problems at an acceptable cost, and to get the data to set the thresholds. All thresholds in the kit are provisional until pilots calibrate them.

## Before you start

1. Copy the kit ([README quick start](../README.md#quick-start)).
2. Fill in the pilot charter: `templates/pilot-charter.md`. Keep it to one page.
3. Run `python bots/doctor.py --tests <test folders>`. Fix each item that it reports.
4. Do the code host settings in the doctor's "Check by hand" list.
5. Record the baseline from the last 2 sprints: escaped defects, flaky tests and median PR review time. Without a baseline, the pilot cannot show a change.

Start at Level 1 if the team has no tags yet. Go to Level 2 in the second sprint.

## What to record from day 1

Record facts as they happen. You cannot rebuild them after the sprint.

| Record | Where | Why |
| --- | --- | --- |
| Each gate decision and its reasons | The gate decision log in the charter, copied from the job summary | Shows if the gate is too strict or too lenient |
| Whether each decision was right | The same log, "Right?" column, filled in after the PR closes | The base for changing a threshold |
| Each human gate: wait and real problem found | `specs/<feature>/gates.md` (`templates/gate-log.md`) | Gate catch rate and wait time |
| Each triage: the agent's state and the human's state | Triage records, `human_state` | Agent accuracy and autonomy level |
| Each escaped defect | `reports/escapes/` (`templates/escape-record.md`) | Shows which stage should have caught it |
| Each waiver | `.aqef/test-guard-waivers.yaml` | Many waivers mean a rule is wrong or the tests are |

Keep the CI output folder (`aqef-out`) of each PR: it has the metrics, the gate decision and the normalized results. CI systems delete artifacts after some time, so copy the decision into the log the same day.

## Each sprint

1. Run the `aqef-improve` skill: one change per escaped defect, and the scorecard (`templates/scorecard.md`).
2. Look at the gate decision log. For each "too strict" or "too lenient" row, find the metric and the threshold that caused it.
3. Propose threshold changes in `.aqef/config.yaml`, with the rows as evidence. The code owner of `.aqef/` approves them. Never lower a threshold only to pass a PR.

## At the end

1. Check the exit criteria in the charter.
2. Decide: continue, change or stop. Write the reasons in the charter.
3. If you want to help improve AQEF, paste the scorecard numbers into the "Adopter scorecard" issue. Share numbers only: no code, ticket text or names (AQEF-005).

## What a pilot can change in AQEF

- Thresholds: mutation score, seeded fault detection, flake rate, eval pass rate and confidence bars.
- Which findings escalate and which only advise. Only facts block a merge (AQEF-002); a pilot can show that a fact is missing from the list, or that one is not a fact.
- Agent autonomy levels, from the triage records.
