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

Before recording: run one case with the Jev judge from first click to finished handover, and replay the labelled cases so that at least one trace has `correct` false. Wait about half a minute after the run for the data to show up.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Sessions, open the session named after the case. The moments are listed in order. Point at `outcome` and `p_process` on the first and the last one (open the two traces if the list does not show scores). | "One work item is one session. Each row is a moment where the companion asked itself: do I know what this person is doing? At first only the inbox is open, the probability is low and it stays quiet. With the email and the attachment open the probability passes the threshold and it offers to take over." |
| 0:20 | Open the moment with `outcome` offer, click the `judge.ask` generation. Show input, output, then latency, tokens and cost. | "This is the model call behind that offer. The input is exactly what was on screen plus the questions. The output is a probability per option, no text. It took this many milliseconds and cost this fraction of a cent, so asking at every step is affordable." Read the real numbers. |
| 0:40 | Tracing table. Filter for the score `correct` being false (in the filter search bar: `scores.correct:false`). Open the hit and show its input and scores. | "Every replayed case writes its evaluation result as a score. Filtering for the failed ones gives the wrong decisions directly. Here it offered although the label says quiet, and the input shows why: this attachment looks like a statement but is not one." Describe what the real trace shows. |

Other filters in the same syntax: `scores.completed:false` for a handover that stopped, `level:ERROR`, `scores.p_process:<0.5`, `tags:jev`.

## 4. Not verified

Checked without keys: the calls go through the real SDK and produce the spans, session id, tags, usage, cost and score requests described above (`tests/test_tracing.py` runs this with no network). Not checked, because it needs a real project: that the keys are accepted, how the Sessions view, the trace view and the cost figure look in the Langfuse UI, the wording of the Settings pages, how long data takes to appear, and filtering by score. The `scores.name:value` filter syntax is from the Langfuse documentation, which says the filter search bar on Langfuse Cloud needs the "Langfuse v4 preview" switched on; without it, use the filter sidebar of the table. With no network the SDK logs export errors and retries for a few seconds when the program exits.
