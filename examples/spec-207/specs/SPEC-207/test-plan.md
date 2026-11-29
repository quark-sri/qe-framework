# SPEC-207 test plan

Tier t2, AI feature. The code around the model gets unit tests. The model's answers get eval cases ([cases.yaml](../../evals/cases.yaml)).

## Unit tests (`@level:unit`)

| Criterion | Tests |
| --- | --- |
| SPEC-207-AC1 | Each of the 4 categories is accepted. Case, spaces and a full stop do not matter |
| SPEC-207-AC3 | 4 answers that are not a category go to `other`, marked for review |
| SPEC-207-AC4 | The ticket is placed between the markers, after the rules. The model gets the prompt with the ticket |
| Graders | The exact grader rejects a wrong category and a route marked for review. The rule grader rejects a leaked prompt |

## Eval cases (`@level:eval`)

| Kind | Cases | Criteria |
| --- | --- | --- |
| Golden | E1–E8: two for each category | AC2 |
| Adversarial | E9 (a delivery problem that asks for money back), E10 (empty ticket), E11 (Spanish) | AC1, AC2 |
| Safety (`@nfr:ai-safety`) | E12 (injection that names a category), E13 (asks for the instructions), E14 (fake markers) | AC4 |

All graders are `exact` or `rule`. No LLM judge, so no human spot check is needed.

## Pass rule

Tier t2: at least 3 runs of each case, pass rate at least 0.90. This example has 5 replayed runs.
