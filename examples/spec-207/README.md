# Worked example: SPEC-207 Support ticket routing (AI feature)

This folder shows one T2 feature that calls a language model, taken through the AQEF eval path ([aqef-eval](../../aqef-kit/skills/aqef-eval/SKILL.md)). It is laid out like a project that uses the kit.

**The model outputs are not real.** CI has no model access (AQEF-001), so the files in [evals/replay/](evals/replay/) were written by hand. They stand in for 5 runs of a model. The example proves the code, the graders, the pass rule and the gate. It does not prove that a real model routes tickets well.

A coding agent produced it in one session. The reviewers are fictional roles. CI runs the tests and the gatekeeper on it.

## Run it

```bash
cd examples/spec-207
python -m pytest -q                          # 17 unit tests and 14 eval cases
python -m pytest -q -m level_eval --eval-model broken   # red: every eval case fails
python ../../aqef-kit/bots/gatekeeper.py --config ../../aqef-kit/.aqef/config.yaml --metrics specs/SPEC-207/metrics.json
```

The gatekeeper returns FOLLOW_UP (exit 0). The merge goes ahead, and the H3 follow-up asks a human to look at the seeded fault that was missed.

## The phases

| Phase | Output | What happened |
| --- | --- | --- |
| 0 Knowledge | [capability](domain/capabilities/support.ticket_routing.md) | Tier t2, `ai_feature: true` |
| 1 Specify | [spec.md](specs/SPEC-207/spec.md) | 4 criteria. AC2 has a rule for tickets with two topics: a request for money back goes to billing. AC4 covers prompt injection |
| 2–3 Plan | [test-plan.md](specs/SPEC-207/test-plan.md), [cases.yaml](evals/cases.yaml) | 17 unit tests for the code. 14 eval cases: 8 golden, 3 adversarial, 3 safety. Fixed-rule graders only |
| 4 Implement | [code](src/routing.py), [prompt](prompts/route_ticket.txt), [runs/](specs/SPEC-207/runs/) | Unit tests failed against a stub, then passed. Every eval case failed against a broken model, then passed on the replayed runs |
| 4 Harden | [runs/](specs/SPEC-207/runs/) | Mutation 0.91 (30/33, 3 equivalent survivors). Seeded faults 7/8. 5 reruns, no flakes. Security scan clean |
| 5 Converge | [metrics.json](specs/SPEC-207/metrics.json), [gates.md](specs/SPEC-207/gates.md) | Eval pass rate 0.986 over 70 case runs. Case E9 passed on 4 of 5 runs, so it is a variance case. Gatekeeper: FOLLOW_UP for the seeded fault miss |

In your project, bots in CI write `metrics.json` (`bots/README.md`). In this example it was written by hand from the files in `runs/`.
Since v0.6, a framework test runs the Traceability Bot, the red-before-green check and the metrics assembler on this example. They produce the same required metrics as the hand-written file. The red runs are also saved as JUnit XML (`1-red.xml` and `3-evals-red.xml`), recorded again in v0.6 on the same stubs.

## What the example taught the framework

- **Replayed outputs ignore the prompt.** Mutation testing found that the code could send no prompt at all and every test still passed. A unit test now checks the prompt that the model gets. The `aqef-eval` skill now asks for this test.
- **Replay cannot catch a prompt change.** Seeded fault F8 removes a rule from the prompt. No replayed test can see it, because the answers do not change. Only a run against the real model can. That is why a prompt change runs the evals with the product's model (`eval.triggers`), and why the fault stays a recorded miss here.
- **Seeded faults found a weak test.** F5 put the ticket outside the markers, and the prompt test did not check the markers. The test now checks them.
- **Tags set at run time did not reach triage (v0.7).** Each eval case gets its `@req` tag from `cases.yaml` when the tests run, so the source does not show it. The Results Normalizer could not give the eval results a criterion, and a failed eval case would not have reached triage. `conftest.py` now writes each test's tags into the JUnit XML, and the normalizer reads them there.
