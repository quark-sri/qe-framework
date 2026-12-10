# Bots (deterministic automation)

Bots do exact work. They do not use an LLM. Use your CI system, scripts or existing tools. Each bot has a fixed contract.

| Bot | Input | Output | Typical tools |
| --- | --- | --- | --- |
| Execution Bot | Tags or test list, environment | Raw results, artifacts | CI jobs, dev container, `commands` in config |
| Results Normalizer | JUnit XML, test files with tags | One record per test case per `schemas/test-result.schema.json` (JSON lines) | `normalize.py` (sample here). Allure, k6, ZAP, axe: convert to JUnit XML first |
| Traceability Bot | Spec, test files with tags | `criteria_coverage`, matrix (criterion → tests), untagged tests | `traceability.py` (sample here) |
| Red-before-green check | Diff between base and head, red-run JUnit XML | `red_before_green_all`, new tests not proved | `redgreen.py` (sample here) |
| Metrics assembler | Bot outputs, capability files, triage records, optional metrics | The metrics file for the gatekeeper | `metrics.py` (sample here) |
| Mutation Bot | Changed files | Mutation score, survivors | PIT, Stryker, mutmut, Stryker.NET |
| Flake Bot | Test list, rerun count | Flake rate, quarantine list updates | CI rerun job |
| Test Guard | Diff between base and head | Violations: deleted test files, removed tests, removed assertions, new skips, added retries, removed eval cases | `testguard.py` (sample here); `qestack guard` |
| Quality Gatekeeper | Metrics JSON, `.aqef/config.yaml` | PASS / FOLLOW_UP / FAIL / ESCALATE with reasons | `gatekeeper.py` (sample here) |
| Doctor | Your repo | What is missing for Level 1 and Level 2 setup, with a fix for each item | `doctor.py` (sample here) |
| Report Builder | Normalized results, previous run | Dashboard data: layer, capability, delta, health | Script + Allure / Grafana / ReportPortal / BI |

## On every pull request (Level 2)

`pr-gate.sh` runs the sample bots in order and gives one decision for the pull request:

1. The Test Guard and the red-before-green check, on the diff.
2. For each spec folder that the pull request changes (`specs/<feature>/`): the Traceability Bot, the metrics assembler and the Quality Gatekeeper. The worst decision wins.

```
bash bots/pr-gate.sh origin/main results.xml
```

`results.xml` is the JUnit XML of the test run of the pull request. The script writes `aqef-out/decision`, `aqef-out/summary.md` and the normalized results `aqef-out/results.jsonl` (for triage), and exits with the gatekeeper's exit codes. A pull request that changes no spec gets `NO_SPEC`: only the Test Guard runs.

- **GitHub Actions:** copy `ci/github-actions.yml` to `.github/workflows/aqef.yml`. `ESCALATE` waits for a reviewer of a protected environment, so the human gate uses a GitHub feature, not a bot. The file says how to set it up.
- **GitLab CI and others:** run the same script in a merge request job. In GitLab, set `allow_failure: {exit_codes: [2]}` on that job, and add a `when: manual` job in a protected environment as the human gate.

## Setup

The sample bots need Python 3.10+ and two packages:

```
pip install -r bots/requirements.txt
```

## Quality Gatekeeper (`gatekeeper.py`)

```
python bots/gatekeeper.py --config .aqef/config.yaml --metrics metrics.json [--json]
```

| Decision | Exit code | Meaning | CI action |
| --- | --- | --- | --- |
| `PASS` | 0 | No blocking fact, no escalation that blocks | Merge. Post `advisories` as a comment |
| `FOLLOW_UP` | 0 | Escalation on a `follow_up` tier, or the PR is in the T3 audit sample | Merge. Open a task for each gate in `gates` |
| `FAIL` | 1 | A blocking fact (see the blocking budget in `docs/AQEF.md`) | Do not merge |
| `ESCALATE` | 2 | Escalation on a `block` tier, or the tier always needs H3 | Merge waits for the human gate |
| `ERROR` | 3 | Missing file, invalid YAML or JSON, or a schema violation | Fix the input. Never treat it as a pass |

Rules (framework decision AQEF-002):
- The metrics file must match `schemas/metrics.schema.json`. Bots in CI write it. Agents must not.
- Every metric in `gate.required_metrics` must be present. A missing one is a FAIL: a broken bot must not let bugs through.
- Missing `gate.advisory_metrics` give an advisory only.
- `nfr_results` maps each NFR type to `pass` or `fail`. A type that the tier requires but that has no result is an escalation.
- `nfr_not_applicable` maps an NFR type to a reason, for example `{"accessibility": "No user interface in this change"}`. A human approves it at H1 and writes it in the spec front matter (`nfr_not_applicable:`). The metrics assembler copies it. The missing result then becomes an advisory. A blank reason does not count, and a real result always counts.
- The T3 audit sample is picked from a hash of `feature`, so the same PR always gets the same answer.
- `ai_feature: true` means the change touches a capability marked `ai_feature: true` in `domain/capabilities/` (AQEF-003). Then:
  - `eval` (cases, runs, pass rate) is a required metric. A missing `eval` is a FAIL.
  - Fewer runs than the tier's `eval_runs` is a FAIL: the pass rate is not measured.
  - A pass rate below the tier's `eval_pass_rate_min` is an escalation. The threshold is not calibrated yet.
  - `variance_cases` (cases that passed on some runs and failed on others) gives an advisory.
  - `ai-safety` is a required NFR. It can be marked not applicable at H1, like any NFR.

## Test Guard (`testguard.py`)

```
python bots/testguard.py --base origin/main [--head HEAD] [--json]
```

It compares the base and head commits and checks each changed test file (`test_guard.include` in the config):

| Rule | Violation |
| --- | --- |
| `deleted_test_file` | A test file is deleted |
| `removed_tests` | Fewer test definitions than before |
| `removed_assertions` | Fewer assertions than before |
| `added_skip` | A skip, ignore, disable or focus marker is added |
| `added_retry` | A retry or rerun setting is added |
| `removed_eval_cases` | An eval data file (`.yaml`, `.yml`, `.json`, `.jsonl`) has fewer cases than before. A case is a `- id:` item or a JSON object with an `"id"` |

The patterns cover pytest, unittest, JUnit, TestNG, Kotlin, NUnit, xUnit, MSTest, Jest, Vitest, Mocha, Playwright, Cypress, Go and Gherkin. They count lines, so a moved or rewritten test is not a violation, but a test with fewer assertions is.

A planned removal needs a waiver in `.aqef/test-guard-waivers.yaml`:

```yaml
- path: tests/test_old_api.py
  rule: deleted_test_file
  reason: API v1 removed in SPEC-201
  approved_by: jane.doe
```

Waived violations do not fail the build. They go to the gatekeeper as `test_guard_waived`, and a human confirms them.

The Test Guard checks only that `approved_by` is filled in. Who approved is checked by your code host: copy `templates/CODEOWNERS.example` and turn on "Require review from Code Owners". Then every change to the waivers file waits for an owner's review, so an agent can propose a waiver but cannot approve it.

Exit codes: 0 clean or all waived, 1 violations, 3 bad input.

## Traceability Bot (`traceability.py`)

```
python bots/traceability.py --spec specs/SPEC-142/spec.md --tests tests [--json]
```

- Criteria are the list items in the spec that start with a bold ID: `- **SPEC-142-AC1** ...`.
- Tags are read from the test files, as in `taxonomy/tags.md`: Gherkin tags, JUnit `@Tag`, pytest markers and Playwright tags. Tags on `pytestmark`, a class, a `describe` block or a Gherkin `Feature` apply to every later test in the file.
- `criteria_coverage` is the share of criteria with at least one test.
- It fails (exit 1) on a test without `@cap`, `@level`, or `@req`/`@nfr`, and on a `@req` that is not in the spec.
- Tags must be literal. A tag built at run time counts as present, but not for coverage. The bot lists such tests.

## Red-before-green check (`redgreen.py`)

```
python bots/redgreen.py --base origin/main --red specs/SPEC-142/runs/*red*.xml [--json]
```

- A new test is a test definition that the diff adds and does not only move.
- Its proof is a test case with the same name in a red-run JUnit XML file. Every matching case must have failed. Parametrized cases count.
- Every common runner writes JUnit XML: pytest `--junitxml`, Maven Surefire, Gradle, Playwright, Jest (`jest-junit`), Go (`go-junit-report`) and Cucumber.
- `red_before_green_all` is false when a new test passed on the red run or has no red run.

## Metrics assembler (`metrics.py`)

```
python bots/metrics.py --trace trace.json --redgreen redgreen.json --testguard testguard.json \
  --results results.xml [--triage triage/<run-id>] [--extra tools.json] --out metrics.json
```

| Metric | Source |
| --- | --- |
| `feature`, `criteria_coverage`, `nfr_not_applicable` | Traceability Bot and the spec front matter |
| `red_before_green_all` | Red-before-green check |
| `test_guard_violations`, `test_guard_waived` | Test Guard |
| `tier`, `ai_feature` | The capability files of the `@cap` tags. The highest tier wins |
| `new_product_defects` | Triage records with state `product_defect_new`. 0 when the test run has no failures. Left out when failures are not triaged, so the gate fails closed |
| Optional metrics | `--extra` files from your own tools: mutation, seeded faults, flake rate, NFR results, eval results |

An `--extra` file cannot set a metric that a bot owns.

## Results Normalizer (`normalize.py`)

```
python bots/normalize.py --results results.xml --tests tests --out results.jsonl
```

- Each JUnit test case is matched to its test in the source, as in the red-before-green check, and gets that test's tags. Risk comes from `@risk`, or else from the capability tier.
- `error_signature` is the failure type and the first line of the message, with numbers removed. The same fault in different runs gets the same signature, so triage can group failures.
- It fails (exit 1) when a failed test case cannot be normalized, because triage would not see that failure.
- Tags in the JUnit XML count too: properties named `tag`, with a value such as `req:SPEC-1-AC2`. Use them for tags that are set at run time, which the source does not show. For pytest, add this hook to `conftest.py`:

```python
def pytest_collection_modifyitems(items):
    for item in items:
        for mark in item.iter_markers():
            if mark.name in ("cap", "req", "nfr", "defect", "owner", "quarantine"):
                item.user_properties += [("tag", f"{mark.name}:{value}") for value in mark.args]
            elif mark.name.startswith(("level_", "risk_", "suite_")):
                item.user_properties.append(("tag", mark.name.replace("_", ":", 1)))
```

## Doctor (`doctor.py`)

```
python bots/doctor.py --tests tests
```

Run it in the root of your repo after you copy the kit. It lists what is missing for the Level 1 and Level 2 setup (`docs/core.md`), with one fix for each item. It only reads files and blocks nothing. Code host settings are not in the repo, so it lists them as checks to do by hand.

## Eval trigger

For AI features (AQEF-003), a PR that changes a prompt, the model version, the retrieval index or the eval cases runs the eval suite. Use the path filter of your CI system with the paths in `eval.triggers` in `.aqef/config.yaml`. No bot is needed.

GitHub Actions:

```yaml
on:
  pull_request:
    paths: ["prompts/**", "evals/**", "config/model.yaml", "rag/index-version.txt"]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest -q -m level_eval   # commands.eval
```

GitLab CI: use `rules: - changes:` with the same paths.

If the index is rebuilt outside the repo, run the eval job after each rebuild too.

## Flake rate

The Flake Bot computes `flake_rate` for the gatekeeper:

```
flake_rate = flaky tests / tests run
```

A test is flaky when it both passes and fails on the same commit. Count the tests in the gating stages (`stages` with `gating: true`) over the last 14 days, plus the reruns of the new tests in this PR (`flake_reruns` per tier). The gatekeeper compares the result with `suite_rules.gating_flake_rate_max`.

## The other bots

The other bots are contracts: build them with your CI and tools. The Report Builder feeds reports. The gate does not need it.
