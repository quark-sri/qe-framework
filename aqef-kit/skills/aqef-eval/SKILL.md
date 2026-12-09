---
name: aqef-eval
description: AQEF eval path for a feature that calls a model (LLM, RAG or agent). Designs eval cases, runs each case several times with the team's own test runner, and reports the pass rate and the variance cases for the gate. Use after gate H1 for a capability marked ai_feature, and when a prompt, a model version or a retrieval index changes.
---

# AQEF eval path

Model outputs vary. An eval case does not pass or fail on one run. Each case runs several times, and the gate checks the pass rate (AQEF-003). The eval calls the product's model with the product's own access. AQEF adds no model access.

Replayed model outputs test the code and the graders, not the model. A prompt or model change needs a run against the product's model.

## When
- Phase 2, for a capability with `ai_feature: true` in `domain/capabilities/`.
- Each PR that changes a path in `eval.triggers` in `.aqef/config.yaml`. CI then runs `commands.eval`.

## Steps
1. Run `eval-designer`. Output: `evals/<capability>/cases.yaml`.
2. Run `test-plan-reviewer` on the cases in a fresh session. Each case needs an expected result from the spec and one grader.
3. Write the eval test with the team's test runner: one test per case. The test runs the case `eval_runs` times (a tier setting) and grades each run.
   - A case that fails on every run fails the test. Triage treats it like any other failure.
   - A case that passes on some runs and fails on others does not fail the test. It is a variance case (`model_variance`).
   - The run writes a summary: cases, runs, pass rate (passed case runs ÷ all case runs) and variance cases.
   - Add a unit test that checks the prompt the model gets. Replayed or stubbed outputs ignore the prompt, so the eval cases cannot catch a wrong prompt.
4. Prove red before green. Run the cases against a stub or a broken prompt that gives wrong answers. Save the red run as JUnit XML in `specs/<feature>/runs/`, with `red` in the file name.
5. If there are `judge` cases, a human labels a sample of the judged runs (at least 10%, and at least 5). Record the agreement with the judge in `specs/<feature>/runs/`. If the agreement is below 90%, fix the rubric before you trust the judge.
6. Run `commands.eval`. In CI, write the summary to `aqef-out/extra/eval.json` as `{"eval": {...}}`. The metrics assembler adds it to the metrics file and sets `ai_feature: true` from the capability file. The gatekeeper decides (`bots/README.md`).

## Must not
- Rerun a case to turn a failed run into a pass. Every run counts.
- Remove or weaken a case, or lower `eval_runs` or `eval_pass_rate_min`, to pass a PR.
- Write the metrics file.

## Outputs
The case file, the eval test, the eval summary, red evidence, and the judge spot check record.
