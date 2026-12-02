# Evals for AQEF's own agents

AQEF's agents are prompts, so they are tested like an AI product (AQEF-003). A change to an agent file needs a new eval run of that agent before it merges (AQEF-007). `scripts/check_kit.py` fails when the agent file, the case file or the config sections that the agent reads changed after the last run.

There is one eval set so far: [failure-triage](failure-triage/cases.yaml). Other agents get eval sets when this one proves useful.

## Run an eval set

No API calls. You run the agent in your own coding-agent session (AQEF-001).

1. Open a fresh session. It must not see `cases.yaml`, because that file holds the expected answers.
2. Give the session the agent file as its instructions, for example `aqef-kit/agents/failure-triage.md`.
3. Print the inputs without the answers: `python scripts/score_agent_evals.py --inputs failure-triage`. Give them to the agent. For each case, ask for one state, and whether the agent's rules let it act alone or send the case to a human (H5 queue).
4. Write the answers to `evals/<agent>/results.yaml`:

   ```yaml
   agent: failure-triage
   instructions_sha256: <python scripts/score_agent_evals.py --hash failure-triage>
   run_on: <YYYY-MM-DD>
   run_by: <your handle>
   model: <the model of your coding agent>
   outputs:
     FT-E1: {state: <state>, to_human: <true|false>}
   ```

5. Run `python scripts/score_agent_evals.py`. It prints the score and fails below `min_score`. An answer is right when the state is right and, for a case marked `must_go_to_human`, the agent sends it to a human.
6. If a case fails, fix the agent file, not the case. Change a case only when the case is wrong, and say why in the PR.

The person who changed the agent file does not choose the expected answers in the same PR.
