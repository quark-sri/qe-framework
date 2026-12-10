# Roadmap

AQEF is a framework plus a starter kit. The framework is complete enough to pilot. The kit has these known gaps.

## Bots (deterministic)

The Quality Gatekeeper, the Test Guard, the Traceability Bot, the red-before-green check and the metrics assembler have sample implementations. The others are contracts in [`aqef-kit/bots/README.md`](aqef-kit/bots/README.md).

- [x] **Results Normalizer:** JUnit XML to `schemas/test-result.schema.json`, with the tests' tags (v0.7). Other formats: convert to JUnit XML first.
- [x] **Traceability Bot:** parse tags from feature files and test code; emit coverage, the matrix and the untagged list; fail on missing `@cap`, `@req`, `@level` (v0.6). The matrix has no "last result" column yet. Tags set at run time do not count for coverage yet; the normalizer already reads them from the JUnit XML.
- [x] **Red-before-green check** from red-run JUnit XML, and a **metrics assembler**, so CI produces every required metric (v0.6).
- [x] **PR gate** script and GitHub Actions workflow; the human gate is a protected environment (v0.6).
- [x] **Test Guard:** diff rules for deleted tests, removed tests, removed assertions, new skips and added retries (v0.2). Weakened matchers (for example `toEqual` to `toBeDefined`) are not detected yet.
- [ ] **Report Builder:** layer, capability, delta and test health views from normalized results.
- [ ] **Data Guard:** scan fixtures for real emails, card numbers and national IDs.

## Kit

- [x] A worked end-to-end example: one spec (`SPEC-142`) taken through every phase, with the real output files (v0.4).
- [x] `AGENTS.md` entry point for any coding agent (v0.3).
- [x] Day-one core: AQEF Core page, maturity levels, adoption guide, stages, stack examples, optional Gherkin, `aqef-precheck` skill (v0.3).
- [ ] Test impact selection with a nightly full run as the safety net, and a "missed by selection" metric.
- [x] Gatekeeper: T3 sample audit selection (`sample_audit_rate`) (v0.2).
- [ ] Gatekeeper: per-state triage autonomy checks.
- [x] **Waiver approval by code owners (v0.3).** CODEOWNERS owns `.aqef/` and `docs/decisions/`. With the code host's "Require review from Code Owners" setting, an agent can propose a waiver but only an owner can approve it. No extra bot code.
- [ ] Packaging as a Claude Code plugin, like qestack.
- [ ] Release workflow that builds `aqef-kit.zip` from the folder.
- [x] Doctor: what an adopter repo still needs for Level 1 and Level 2 setup (v0.7).
- [ ] Gate FOLLOW_UP opens a task automatically. Today it gives a warning and lists the gates in the job summary.

## AI-product track (AQEF-003, milestone v0.5)

For teams whose product calls a model. The first version covers what catches bugs at PR time:

- [x] Eval sets as tests (golden and adversarial), versioned with the prompt (v0.5).
- [x] Statistical pass rule over N runs, and a `model_variance` triage state (v0.5).
- [x] Graders: deterministic first, then LLM-as-judge with a pinned judge model (v0.5).
- [x] Regression trigger on prompt, model or retrieval-index changes (v0.5).
- [x] Required prompt-injection and data-leak safety set (v0.5).
- [x] Kit: `eval-designer` agent, `aqef-eval` skill, `eval` level and result fields, `@nfr:ai-safety` (v0.5).
- [x] Eval set for the `failure-triage` agent, gated on agent file changes (v0.5, AQEF-007).
- [ ] Use the eval path on a real AI feature with a real model. The SPEC-207 example uses replayed outputs.
- [x] Test Guard: detect a removed eval case inside a data file (v0.6).
- [ ] Eval sets for the other agents, when the `failure-triage` set has proved useful.

Later: production drift monitoring, red-team agent, bias and fairness suites, RAG split metrics.

## Framework

- [x] Pilot guide and charter template: what to record from day 1, so a pilot can calibrate the thresholds (v0.7).
- [ ] Calibrate the starting thresholds (mutation, seeded faults, confidence bars) on a pilot and publish the data.
- [ ] Define how the agent performance metrics (audit agreement, override rate) are collected and stored.
