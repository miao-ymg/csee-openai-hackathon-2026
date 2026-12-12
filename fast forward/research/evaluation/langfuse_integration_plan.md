# Langfuse integration plan

Use Langfuse to answer one question during development. **What caused a wrong interruption, and did fixing it improve the experience on new cases?** Record the expected decision and evidence of the actual decision, delivery and final state. A timing policy can look correct in a model output and still show a stale nudge.

## Runtime instrumentation

Use the Python SDK for the browser controller and experiment runner. Create a root observation with `get_client()` and `start_as_current_observation(as_type="span", ...)`. Instrument calls to the timing or draft model as generation observations. Trace tool requests independently of tool outcomes. Use SDK-supported context propagation across callbacks so events attach to the same episode. When the evaluator exits, flush once so its final scores arrive. Pin and verify compatible SDK versions at implementation time. [Langfuse SDK overview](https://langfuse.com/docs/observability/sdk/overview)

| Observation | Record |
|---|---|
| `workflow_episode` | Synthetic episode ID, state version, fixture version, build/commit ID, policy version, mapped scenario family, environment and start/end status. Group related episodes under a pseudonymous session. |
| `context_observation` | Coarse page type, synthetic record ID, status, contact cue, recent-activity bucket, has-equivalent-note flag, focus mode and state revision. Emit at meaningful transitions. |
| `trace_recipe_retrieval` | Chosen demonstration IDs, source, extracted step and match reason. Record whether a usable recipe was available. |
| `intervention_decision` | Model or rule version, timing features, candidate action/next step, eligibility result and reason code. Include offer, silent, clarify and suppress. |
| `offer_delivery` | Whether the suggestion actually displayed, observation-to-display delay, originating revision and suppression reason if it never rendered. |
| `operator_response` | Accept, dismiss, edit, clarify, cancel, expiry, or ignore. Record reason only if explicitly supplied. Track changed field names, without raw sensitive values. |
| `execution` | Approved scope ID and pseudonymous order ID, phase, action kind, result, retries, elapsed time and state revision. Child spans for computer-use plan, action dispatch, clarification/authorization and re-read. |
| `verification` | Receipt found, matching order/text/status, visible uniqueness, and error category. The offline evaluator records the independent fixture outcome. |

Store a normalized reason such as `busy_input`, `missing_contact_evidence`, `equivalent_notice`, `dismissed`, `revision_changed` or `receipt_unverifiable`. Capture input/output tokens or cost when the provider supplies them. Choose sample field names that are versioned and consistent across the baseline and revision.

## Datasets, experiments and scores

- Create two project datasets such as `order_follow_up_dev_v1` and `order_follow_up_holdout_v1`. Items contain event prefixes and fixture versions. Keep expected outputs and scenario notes available only to the evaluator. Use `get_dataset(...)` and the dataset's `run_experiment(...)` to compare pinned baseline and improved runs. The SDK supports deterministic item evaluators and run-level aggregates. In browser mode use serial or isolated browser contexts to avoid shared-state contamination. [SDK experiments](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)
- Attach boolean/categorical scores such as `timely_offer`, `false_interrupt`, `authorization_violation`, `receipt_verified` and `failure_reason` at the applicable episode or observation. Use `create_score(..., trace_id=...)` for asynchronous scoring, also passing the observation ID when targeting a child. For in-context scoring the SDK documents observation or trace score methods. Record data source and evaluator version. Human votes and LLM-judge scores use separate names. [SDK and API scores](https://langfuse.com/docs/evaluation/evaluation-methods/scores-via-sdk)
- Use the experiment comparison and trace list for the demo. Filter by scenario family and decision reason. A saved view for false interruptions, missed offers and invalid approval is sufficient. Include a failure trace and its matching revised trace. Prefer reporting counts and denominators alongside a chart or score.
- Filter development baseline traces to false interruptions, inspect event→decision→delivery and confirm how many failures share a reason. Add a minimal equivalent case to the dev set, capture the policy change and compare held-out outcomes. Keep regression scenarios that appeared after freeze in the next evaluation version.

## Developer access and privacy

Open traces in the Langfuse UI or use an authorized project-scoped MCP/CLI connection to inspect experiment summaries and observations. Langfuse documents both interfaces and the official agent skill. Verify region/host, access level and credential handling before connecting. For the hackathon, the integration plan assumes no live project access during research. [Langfuse MCP](https://langfuse.com/docs/api-and-data-platform/features/mcp-server) · [Langfuse CLI](https://langfuse.com/docs/api-and-data-platform/features/cli) · [Official agent skill](https://github.com/langfuse/skills)

Use fictional fixtures for screenshots and draft text sent to the model. In telemetry store stable pseudonyms, semantic features and outcome. Omit raw screen captures, historical recordings, DOM dumps, customer messages, credentials and audio from telemetry. Prefer explicitly instrumented spans over unreviewed full-payload integrations. Use a dedicated demo project with narrow access. Configure a separate minimal synthetic trace or an export containing only necessary IDs and measures for judges.

Runtime guards for origin, action scope, current record, cancellation and pending approval execute before the browser accepts mutations. Offline fixtures verify those controls and the final outcome. Telemetry export failure may leave a trace gap and should never authorize an action.
