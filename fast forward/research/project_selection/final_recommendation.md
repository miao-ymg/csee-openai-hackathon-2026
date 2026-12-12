# Recommendation

Build **pending-order follow-up for store support staff**. In a local practice store, the assistant notices when a person has opened a pending order with a documented reason to contact the customer. It offers to prepare an editable update in the order page. The person approves the exact draft and order before any simulated notification. The agent operates the visible UI and verifies the resulting history entry.

**Pitch.** Con-Fusion learns how support staff update pending orders, steps in when a case is ready, and waits for approval before recording the customer update.

## Why this workflow

WONDERBREAD's Hugging Face conversion contains **eight human recordings across two task variants**, WebArena IDs **494 and 495**. One of those recordings was already in the local sample. The variants exercise different orders and message text. The original task gives the human the message, so it supports learning UI actions and sequencing. The intervention trigger, drafting policy, ambiguity handling and permission model are proposed product decisions. WebArena grades message content on the expected order. The prototype needs its own checks for the approval and notification state. [WONDERBREAD conversion](https://huggingface.co/datasets/tkukurin/wonderbread) · [Original release](https://zenodo.org/records/14094162) · [WebArena task definitions](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)

The strongest alternative is **sales-order reports**. Report dates and report type make excellent deterministic checks, with 15 recordings across three sales-order tasks and ten more recordings for refund and tax variants. The handoff is about clarifying the period, with fewer opportunities to show how the user controls a consequential action.

The safest fallback is **Marble's invoice desk**. It already has a browser environment, one recorded reminder branch and one recorded follow-up branch. Both are explicitly synthetic. A team member can record new fictional cases for development and evaluation if the fallback is selected. Verify upstream reuse terms before redistributing source or recordings. [Marble's invoice desk and traces](https://github.com/marble-company/make-it-hackathon/tree/1958e83d4859937b826114b2de3d502962643e03/data/invoice-follow-up)

## Judging criteria

| Criterion | What the prototype can show |
|---|---|
| Marble · Timing | Stay silent on the general list, while the person is typing, and after dismissal. Offer on an eligible pending order after the context settles. Score early offers separately from missed offers. |
| Marble · Trust | Show the evidence for the offer, make the draft editable, ask one focused question for missing facts or ambiguous order identity, and require fresh approval after changes. |
| Marble · Depth | Have the agent use a visible browser to open the notes area, enter the approved text, click the authorized control and read back a receipt. Use the fixture oracle only in the evaluator. |
| Marble · Fit | Put a small dismissible action beside the order notes. Let the operator continue typing, ignore it, or defer it in the tab where they already work. |
| Langfuse · Fit to the problem | Log both offers and silence with the order state, recent activity features, retrieved demonstration IDs, decision and reason. A failure trace can distinguish wrong timing from wrong order, unsupported draft claims or a tool failure. |
| Langfuse · Real improvement | Compare the same baseline and revised policies on fixed held-out episodes. Show one real trace that explained a baseline error, the targeted policy change, paired counts, and any loss in timely recall. |

The Marble repo corroborates the companion-in-the-workflow and timing goals. The six rubric labels above are from the team brief, which attributes the Langfuse labels to the event presentation. [Marble challenge](https://github.com/marble-company/make-it-hackathon) · [Team challenge brief](../../CHALLENGE_CONTEXT.md#5-langfuse-challenge)

## Smallest convincing implementation

1. **One local browser desk.** Seed a short orders list and a detail view with status, order ID, fulfillment note, a draft field, a simulation-only approval and save control, and a visible history. Include two eligible variants, an already-contacted order, one missing fact and a completed order. Use fictional data and no mail service.
2. **Demonstration evidence.** Curate a few human recordings into two short recipes with source IDs and semantic action sequences. Extract what a person checked, the order in which they acted and the history state that followed. Retrieve the applicable recipe by current page state and task stage. Use its next-step candidates to constrain the planner. Show the retrieved IDs and path in a trace. Use separate fixture cases to test the product decision about whether to interrupt.
3. **Timing and handoffs.** The observer watches only the practice tab. On a settled detail view with pending status, positive contact evidence and no recent equivalent notification, it can offer a draft. Continue to suppress during active editing and after dismissal for the same case. When the evidence is incomplete, offer a clarification only if there is an established contact task and the person has stopped interacting. Ask for the missing fact, then ground the preview on the answer. Preserve a brief record of an explicit preference such as “keep updates as drafts for this session.”
4. **Authorized execution.** Preview the order, text and effect. On approval, re-read order and state and check the approval is scoped to the current draft. Use an isolated OpenAI computer-use browser adapter for the visible actions. Constrain actions to the fixture and the current phase. Read back the visible history and verify order ID, exact text, notification state and uniqueness. On inconsistent state, stop and show the discrepancy. [OpenAI computer-use guide](https://developers.openai.com/api/docs/guides/tools-computer-use) · [Marble-linked browser example](https://github.com/openai/openai-agents-python/blob/main/examples/tools/computer_use.py)
5. **Evidence of improvement.** Compare a baseline timing policy to a targeted improvement using the same execution and approval controls. Run the fixed policy suite and the small browser suite. Have a stable recorded demonstration and measured results ready for judging. [Evaluation strategy](../evaluation/evaluation_strategy.md)

The differentiator is the **timing policy at the handoff**, grounded in trace-derived workflow steps. Demo two visits to the same order UI with the same fulfillment facts. In one, the operator opens Notes from a support follow-up queue and pauses. In the other, the operator checks the shipping estimate and keeps moving. The decision should change with the observed sequence. A pending status or fixture flag alone is too coarse.

**Stretch goals** include a second type of order update, persistent user preferences, a larger browser-evaluation set, and adaptation to a second store UI. Keep the initial scope to a single browser tab and local simulation. Exclude real Magento deployment, email delivery, full desktop monitoring, multi-agent orchestration, fine-tuning, and a custom observability dashboard.

## Build window and gates

| Elapsed time | Workstream and testable result |
|---|---|
| 0–3 h | Browser lead runs a visible approved click/type/save/readback spike on a fixture. Evaluation lead validates one real trace and pins rubric definitions. Switch to the invoice desk if the order fixture or browser flow takes longer than the spike budget. Verify the browser control path on the fallback before committing to it. |
| 3–10 h | Browser lead builds the smallest orders UI and authorization flow. Policy lead extracts recipes and implements context features and the baseline. Evaluation lead writes fixtures in parallel. |
| 10–17 h | Integrate the nudge, clarification and execution. Record five browser runs covering approve, clarify, dismissal, stale state and no offer. Freeze held-out cases before tuning begins. |
| 17–23 h | Inspect baseline development traces, choose one change, run the held-out policy comparison and repeated browser cases. Save case-level results and one explanation trace. |
| 23–30 h | Rehearse, record a contingency demo, and prepare the video, README and pitch deck. |

For a two-person team, combine policy and evaluation and prioritize the timing comparison before polishing. API credentials, browser setup and judge access to traces are untested. Verify them in the first block once implementation is authorized. The event listing gives **Saturday, December 12 at 23:59 Munich time** as the demo deadline. Use elapsed hours as a budget and cap them at the actual remaining time. [Organizer schedule](https://luma.com/x73mq3l9)

## Demo sequence

Start on the general list and show one quiet decision in Langfuse. Open an eligible order and accept the unobtrusive offer. Show the evidence behind the draft and the browser operating the form after approval. Reopen a flagged case with missing information, answer the question, and show how the offered action changes. If time permits, visibly dismiss a nudge and reopen the same case to confirm it stays quiet. Close on the paired comparison and the actual failure trace that motivated the improvement. The numerical results are to be produced during development.
