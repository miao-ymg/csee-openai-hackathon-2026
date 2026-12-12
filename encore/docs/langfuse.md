# Langfuse tracing

Optional. With no keys in `.env` the companion runs exactly as before and nothing is sent anywhere. The code is `encore/tracing.py`, written against the `langfuse` Python package 5.3.0 (the OpenTelemetry-based SDK).

## 1. Setup

1. Sign up for a free account at https://cloud.langfuse.com/auth/sign-in and create a project.
2. In the project, open Settings, then "API Keys", and choose "Create new API keys". Copy the secret key before closing the dialog: it is shown only once.
3. Put these lines in `.env` in this folder (next to `.env.example`) and fill in the values:

   ```sh
   LANGFUSE_PUBLIC_KEY=
   LANGFUSE_SECRET_KEY=
   LANGFUSE_BASE_URL=
   ```

   `LANGFUSE_BASE_URL` is the region the project was created in: `https://cloud.langfuse.com` for EU (the sign-in link above, and the default if the line is left out) or `https://us.cloud.langfuse.com` for US. `LANGFUSE_HOST` is the old name for the same setting and still works.

4. Check the keys once. It prints `True` or says what is wrong:

   ```sh
   uv run --env-file .env python -c "from langfuse import get_client; print(get_client().auth_check())"
   ```

To switch tracing off without removing the keys, add `LANGFUSE_TRACING_ENABLED=false`.

## 2. What we record

One judged moment is one trace. One handover (the run after an approval) is one more trace.

| In Langfuse | What it is for us |
|---|---|
| Trace `desk.moment`, root span | Input: what was on screen (the state given to the judge). Output: what was decided and why. Metadata: whatever the loop passes. |
| Generation `judge.ask` under it | One call to the decision model. Model name, input (the state and the questions with their option ids), output (the probabilities per question), latency, tokens, cost. |
| Trace `desk.handover` with one span per step | Input and output of each step, for example the status line the page showed. A run that stopped has level ERROR and the reason as its status message. |
| Session | The case id. All moments and the handover of one work item are in one session, in time order. |
| Tags | Trace tags, for example the judge (`jev`, `stub`) and the surface (`desk`). |
| Scores | A number becomes a numeric score, a bool a boolean score, a string a categorical score. Scores of a moment or a handover are attached to the trace; scores of a step are attached to that step. |

The module sends whatever scores the loop passes to `done()`. The names we use: `p_process`, `p_working` (numeric), `offered` (boolean), `outcome` (`offer`, `ask` or `quiet`) per moment; `completed` (boolean) and `actions` (numeric) per handover. When labelled cases are replayed, also pass `correct` (boolean: the decision matched the label) and `expected` (the labelled outcome). Those two make a wrong decision findable by filter.

Tokens and cost appear only if the judge keeps the usage of its last call in `last_usage`. For Jev we send the cost ourselves: input tokens x 0.042 USD per million, output tokens free. For other models Langfuse works the cost out from its own price list, if it knows the model name; otherwise add the price under Settings, "Models".

Tracing cannot stop the companion. If the SDK raises, the error is printed once on stderr and the work goes on. Data is sent in the background; `tracing.flush()` at the end waits for it, at most 10 seconds.

## 3. Shot list for the 1-minute recording

This has to be recorded in your own browser, logged in to the Langfuse project. Everything it shows is already in the project: 4 x 192 `eval.moment` traces (tags `wording:v1` ... `wording:v4`), the dataset `desk-moments` (192 items) and one experiment run per wording (`openai-v1` ... `openai-v4`). The numbers to say come from `docs/langfuse_findings.md`.

Before recording, open these four tabs so no shot waits on loading:

1. Datasets, `desk-moments`, the Experiments (or Runs) tab, with `openai-v1` ... `openai-v4` ticked and "Compare" open. The SDK returned this link for the v1 run as the baseline: https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d/experiments/results?baseline=e25d994ad5f530a6 (add v2 `e6c6b7da79873c42`, v3 `b179419ef15ac048`, v4 `8da1dc248115e5fd` to compare).
2. Tracing, Traces table, filtered by tag `wording:v1` and score `correct` = false (filter sidebar, or the search bar `tags:wording:v1 scores.correct:false` if the "Langfuse v4 preview" is on). It should list 32 traces.
3. The trace `326dabf6caf0e7e2a924ad35ca96da67` (paste the id into the trace search), with the `judge.ask` generation selected.
4. The trace `f40e48b1f8f784bda867d109564ba9c7`.

Experiment traces are in the environment `sdk-experiment`; if the Traces table shows only `default`, that is right for tab 2.

| Time | Tab, what to show | Say |
|---|---|---|
| 0:00 | Tab 1. The comparison of the four runs, the average `correct` and `working_correct` per run. | "Every click of 21 recorded desk cases is one dataset item, 192 in all. We tried four wordings of the question 'is it clear which process this is?'. Same model, same moments. Picking the process is right 99 to 100 percent of the time in all four; the yes/no gate is what differs: v1 is right on 83 percent of moments, v3 and v4 on under 30." |
| 0:15 | Tab 2. The 32 failed v1 moments. Point at the `expected` and `believed` columns (or open two rows). | "These are all the moments where v1 was wrong. Every one has believed = quiet. It never offered the wrong plan; all its mistakes are staying quiet too long. 24 of them come after the plan was already offered, so the user never sees them." |
| 0:28 | Tab 3. The input (the open CSV with columns Code, Legal name, Licence no., Accounts email), then the output: `carrier_onboarding` 1.00, gate `p_working` 0.03. Click `judge.ask`: about 1.4 seconds. | "This is the one handover it missed. The file is obviously a new carrier's details and the process question is sure of it, but the gate says no, because the person has only opened the file. The gate reads 'started working' instead of 'clear which process'." |
| 0:43 | Tab 4, then back to tab 1, the row of the same moment across the four runs. | "Same pattern on held-out data: a cancellation notice, process sure, gate 0.17, so the offer came two clicks late. None of our rewrites fixed it; they made the gate stricter. The eval caught that: v3 would have missed half the held-out handovers. So we kept v1, chosen on the tune split, and the next wording, v5, is written from these traces." |
| 0:55 | Tab 1. | "Each new wording is one more run in this table, scored against the same 192 moments." |

Other filters in the same syntax: `scores.completed:false` for a handover that stopped, `level:ERROR`, `scores.p_process:<0.5`, `tags:jev`.

## 4. Verified and not verified

Verified on 2026-12-12 against the real project, through the API: the keys are accepted; the `eval.moment` traces of four runs arrived within seconds with their tags, input, output, session and scores; `scripts/langfuse_findings.py` reads them back (observations v2, scores v3) and its totals match the local evaluation exactly; the dataset `desk-moments` and the experiment runs were created with the SDK. Not verified, because only a logged-in browser can: how the Sessions view, the trace view, the dataset comparison and the filters look in the UI, and the exact names of tabs and buttons in the shot list. The `scores.name:value` filter syntax is from the Langfuse documentation, which says the filter search bar on Langfuse Cloud needs the "Langfuse v4 preview" switched on; without it, use the filter sidebar of the table. Cost is not shown for the OpenAI judge: it does not keep token usage (see `docs/langfuse_findings.md`, section 5).

## 5. Prompt management and the improvement loop

Two wordings now live in Langfuse prompt management, one version per wording: `gate-question` (versions 1 to 6 are wordings v1 to v6, `production` on version 5) and `column-second-look` (versions 1 to 3, `production` on version 2). `scripts/langfuse_prompts.py` registers what is missing and moves the production label (`--prompt column-second-look --production v2`). The matcher fetches the production version when Langfuse is configured (`tracing.prompt`, cached for five minutes) and falls back to the local text in `encore/matcher.py` otherwise; `ENCORE_WORKING_WORDING=v6` or `ENCORE_SECOND_LOOK_WORDING=v3` asks for another labelled version. Every `eval.moment` trace has the tag `prompt:gate-question:<version>` and the prompt in its metadata, and a `judge.ask` generation made with a managed prompt is linked to it, so a prompt version's page lists the calls that used it.

The loop of 2026-12-12 evening, written up in `docs/improvement_log.md`, used tagged runs (`ENCORE_RUN_TAG=L0` to `L5`, plus `L5b`, a repeat of the final state). Each was pulled back with `scripts/langfuse_findings.py v5 --run <tag> --since <start>` and written as an experiment run on `desk-moments` (now 429 items, the fresh cases included): `L0-baseline`, `L1-second-look-v1`, `L2-second-look-v2`, `L3-clawback-descriptions`, `L4-gate-v6-rejected`, `L5-gate-refit-0.6`. Besides `correct`, `working_correct` and `process_correct`, these runs have `live_ok` (the live desk would not offer the wrong process or columns at this moment) and the categorical `live_outcome`. Experiment traces sit in the environment `sdk-experiment`. To open the comparison, take the experiments results page of `desk-moments` with `?baseline=` set to one run's id: L0-baseline `1b748222e3d7257a` (425 items, four traces were lost to a network drop), L1-second-look-v1 `d445985c30325833`, L2-second-look-v2 `3090eca61c9b80cc`, L3-clawback-descriptions `7bc5ced5c8d289da`, L4-gate-v6-rejected `9126a7598ef15d13`, L5-gate-refit-0.6 `28d9e3aa3f6ba74c`, L5b-final-repeat `b6c60f5490a6746b` (423 items).
