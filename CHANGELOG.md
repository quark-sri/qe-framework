# Changelog

All notable changes to AQEF. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [semantic versioning](https://semver.org/) as described in [`CONTRIBUTING.md`](CONTRIBUTING.md).

## [0.7.0] - 2026-12-13

Theme: ready for a pilot.

### Added
- **Results Normalizer** (`bots/normalize.py`): JUnit XML to result records with the tests' tags, and an error signature to group failures. The PR gate keeps the records for triage. Tags set at run time travel in the JUnit XML as properties; SPEC-207 shows the pytest hook.
- **Doctor** (`bots/doctor.py`): what an adopter repo still needs for the Level 1 and Level 2 setup, with one fix for each item.
- **Pilot guide** (`docs/pilot.md`) and **pilot charter** template: scope, people, exit criteria, and a gate decision log that records whether each decision was right.

### Changed
- The tag finder also reads the optional `suite`, `defect`, `owner` and `quarantine` tags.

### Fixed
- SPEC-207: the 14 eval cases set their `@req` tags at run time, so their results had no criterion. A failed eval case would not have reached triage. The example now writes its tags into the JUnit XML.

## [0.6.0] - 2026-12-09

Theme: a team can reach Level 2 ("Gated") with the kit alone. CI produces every required metric.

### Added
- **Traceability Bot** (`bots/traceability.py`): criteria coverage, the matrix and untagged tests, from the spec and the test tags (Gherkin, JUnit, pytest, Playwright).
- **Red-before-green check** (`bots/redgreen.py`): each new test in a PR must fail in a red-run JUnit XML file in `specs/<feature>/runs/`.
- **Metrics assembler** (`bots/metrics.py`): the gate's metrics file from the bot outputs, the capability tiers and the triage records. Optional metrics come from the team's own tools and cannot override the bots.
- **PR gate** (`bots/pr-gate.sh`) and a GitHub Actions workflow (`ci/github-actions.yml`). `ESCALATE` waits for a reviewer of a protected environment.
- Test Guard rule `removed_eval_cases`.
- Both worked examples: red runs saved as JUnit XML. A framework test checks that the bots produce their hand-written required metrics.

### Changed
- Red-before-green evidence now includes the red run as JUnit XML (kit `AGENTS.md`, automation engineer, precheck, implement-tests and eval skills).
- `nfr_not_applicable` is written in the spec front matter, where the metrics assembler reads it.
- **Harder `failure-triage` eval set (AQEF-007).** 16 cases instead of 11. Inputs show evidence instead of the answer. New cases cover a pass on rerun after a related change, a T1 flaky test, conflicting signals, a partial match to an open defect, and a model version change.
- The eval score also checks routing: a case that the agent's rules send to a human must go to a human.
- The eval hash also covers the case file and the `triage` section of the config. A change to either needs a new eval run.

## [0.5.0] - 2026-12-01

Theme: gate AI features on evals, at pull request time (AQEF-003).

### Added
- **Eval pass rule in the gatekeeper.** For an AI feature (`ai_feature: true`), eval results are a required metric. Too few runs count as missing. A pass rate below the tier minimum is an escalation. `ai-safety` is a required NFR. New tier settings: `eval_runs` and `eval_pass_rate_min` (provisional: 5/3/1 runs and 0.95/0.90/0.80).
- `eval` test level, `@nfr:ai-safety` tag, and the `model_variance` triage state for eval cases that pass on some runs only.
- **`eval-designer` agent, `aqef-eval` skill and eval case template.** Graders with fixed rules first, an LLM judge with a pinned model and a human spot check second.
- **Eval trigger:** `eval.triggers` paths in the config and a CI path filter example. No bot code.
- **Agent security rules** in the kit's `AGENTS.md`: untrusted content is data; remove secrets from logs before triage.
- **SPEC-207 worked example:** a T2 AI feature on the eval path with replayed model outputs. Runs in CI.
- **Evals for AQEF's own agents:** an eval set for `failure-triage`, a scorer, and a `check_kit.py` check that fails when the agent file changed after the last eval run. Decision AQEF-007 (accepted).

### Changed
- The Test Guard config treats files under `evals/` as test files.

## [0.4.0] - 2026-11-28

Theme: the improvement loops, proven on a worked example.

### Added
- **Worked example** (`examples/spec-142/`): one T1 feature through every phase with real evidence: red and green runs, mutation, seeded faults, flake reruns, security scan, metrics, quality report and gate log. CI runs it as a regression test for the framework.
- `check_kit.py` checks the links in `examples/`.
- **`aqef-improve` skill**: each sprint, one escape record and one change per escaped defect, a gate effectiveness review and the scorecard.
- `templates/escape-record.md` and `templates/scorecard.md` (7 metrics with formulas and sources, the same as the opt-in adopter scorecard).

- **NFR not applicable.** H1 can mark a required NFR as not applicable with a reason. The metrics carry it as `nfr_not_applicable`, and the gatekeeper shows it as an advisory instead of an escalation. A blank reason does not count; a real result always counts. Found by the worked example.
- Decision AQEF-006: improvement loop. One change per escaped defect; gates reviewed on evidence; blocking facts and T1 H3 are never relaxed by the review.

### Changed
- The gate log has fixed columns (`templates/gate-log.md`), including the wait time and whether the gate found a real problem, so the scorecard can count them.
- Maturity Level 4 and phase 8 use the `aqef-improve` skill.

## [0.3.0] - 2026-11-25

Theme: any team can start in a week, on any stack and any coding agent.

### Added
- **AQEF Core** (`docs/core.md`): the minimum rules and parts, 4 maturity levels with exit criteria, and the week-1 steps to Level 1.
- **Adopting AQEF** (`docs/adopting.md`): small teams (role pairs, no self-approval), existing codebases (characterization tests, tag as you touch, ratchet from baseline) and teams without formal specs (criteria from tickets, approved at H1).
- Kit `AGENTS.md`: one entry point for any coding agent (rules, skill per phase, where things are). Kit `CLAUDE.md` imports it for Claude Code.
- `stages` in the config: which commands run before the PR, on the PR, after merge, nightly and before release. `check_kit.py` checks that each stage runs only defined commands.
- Commented test commands for Java (JUnit 5 tags), Python (pytest) and Node (Vitest or Jest, Playwright) in the config.
- CODEOWNERS for `.aqef/` and `docs/decisions/`, and `templates/CODEOWNERS.example` for adopters. With "Require review from Code Owners", only an owner can approve a Test Guard waiver or a decision change.

### Changed
- Version numbers are 0.3.0 in the README and the config.
- The install step for `AGENTS.md` and `CLAUDE.md` can run again without duplicate content.
- `aqef-precheck` proposes waivers with an empty approver, so the Test Guard fails until an owner fills it in.
- The rollout plan in `docs/AQEF.md` follows the maturity levels, not a 15-week calendar.
- Gherkin is optional. Scenarios can be a table in `test-plan.md` that meets the scenario contract (ID, criteria, level, given, when, then with source). Optional `@scn` tag.
- `aqef-precheck` skill: the precheck stage, the Test Guard, and tag and red-before-green checks in the agent session before a PR.
- Defect severity scale (critical, high, medium, low) in `gates/human-gates.md`.
- Flake rate formula in `bots/README.md`.
- Level glossary in `taxonomy/tags.md`: one line per test level.
- pytest tag mapping: level, risk and suite are marker names (`level_api`), so `pytest -m` can select them.

## [0.2.0] - 2026-11-23

Theme: a fast, safe gate. QE blocks only on facts, never passes on missing data, and stops agents from weakening tests.

### Added
- **Blocking budget.** Only facts block a merge. Each tier's `on_escalate` routes other findings: `block` (T1), `follow_up` (T2) or `comment` (T3).
- Gatekeeper decision `FOLLOW_UP` (exit 0): merge, and open a follow-up task for the listed gate. Exit code 3 (`ERROR`) for bad input. `--json` output.
- Gatekeeper uses `escalate_gates` and `sample_audit_rate` (stable hash-based T3 audit sample).
- New blocking metrics: `data_guard_violations`. New escalation metric: `test_guard_waived`.
- **Test Guard bot** (`bots/testguard.py`): fails on deleted test files, removed tests, removed assertions, added skips and added retries. Covers 15 test frameworks. Waivers need a reason and an approver.
- `schemas/config.schema.json` and `schemas/metrics.schema.json`. Each config key records who enforces it (`x-aqef-enforced-by`).
- Example records in `schemas/examples/`, validated in CI.
- Agent permission contract in front matter: `kind`, `writes`, `commands`. `check_kit.py` checks it.
- `check_kit.py --root`, and tests that break a copy of the kit to prove each check works.
- **Decision registry** (`docs/decisions/`): one home per decision (`AQEF-001` session-first, `AQEF-002` blocking budget). Other files cite the ID. `check_kit.py` fails when a file states a decision without citing it, cites an unknown or superseded decision, or brings back retired wording.
- `aqef-decision-change` skill and `templates/decision.md`, so adopting teams can keep their own decisions (`D-nnn`) consistent the same way. `paths.decisions` in the config.
- Decisions AQEF-003 (AI-product track, narrow v1), AQEF-004 (speed budget) and AQEF-005 (opt-in adopter scorecards), with an "Adopter scorecard" issue template.
- `speed_budget` config section: PR time targets per tier, gate response targets, and `on_gate_timeout: backup_reviewer` (the only allowed value).
- `AGENTS.md` (and `CLAUDE.md`, which imports it) with instructions for coding agents working in this repo.
- `CHANGELOG.md`, `CONTRIBUTING.md`, `pytest.ini`, `aqef-kit/bots/requirements.txt`. README status table.

### Changed
- **Breaking:** `suite_rules.pr_feedback_minutes_max` is replaced by `speed_budget` (AQEF-004).
- **Breaking:** config key `version: 1` is now `config_version: 2`, plus `aqef_version`. New required sections `gate` and per-tier `on_escalate`.
- **Breaking:** the gatekeeper fails when a metric in `gate.required_metrics` is missing. Before, it treated a missing `new_product_defects`, `test_guard_violations`, `flake_rate` or `ui_share` as 0 and could PASS.
- **Breaking:** metrics files need `schema_version: 1` and `feature`.
- **Breaking:** test results no longer use `level: nfr`. NFR tests keep their real level and set `nfr`. A result needs `requirements` or `nfr`.
- T2 escalations no longer block the merge. H3 runs as a follow-up after merge. T3 escalations are comments.
- `test-review-panel`, `report-analyst`, `coverage-traceability-analyst` and `fault-seeder` no longer have the Bash tool. None of their steps needed it.
- Thresholds are labelled provisional in the config and the docs.
- The docs state that AQEF needs no AI API keys or tokens. Agents run in the team's coding agent session. CI runs only deterministic bots. Triage and reporting after CI are run by a person in their coding agent, on the CI artifacts.
- One term for the lifecycle: "phase" (was a mix of "stage" and "phase").

### Upgrade from 0.1
1. In `.aqef/config.yaml`: replace `version: 1` with `config_version: 2` and `aqef_version: "0.2.0"`. Add the `gate` and `test_guard` sections and `on_escalate` per tier (copy from the kit).
2. Make your CI bots write `schema_version: 1`, `feature` and every metric in `gate.required_metrics`.
3. Run `python bots/gatekeeper.py --metrics <file>`. Exit 3 lists every schema problem.

## [0.1.0] - 2026-11-22

### Added
- AQEF framework doc, 15 diagrams, starter kit (agents, skills, config, templates, gate checklists, tag taxonomy, KB example, schemas), sample gatekeeper, kit consistency check and CI.
