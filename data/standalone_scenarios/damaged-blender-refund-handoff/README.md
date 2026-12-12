# Cedarbridge ERP refund handoff demo data

The main case is `scenario_03`. Melissa Hart reports that the blender from order `#58291` arrived with a cracked pitcher and that the base would not turn on. She requests a refund of **86.39 USD**. The agent checks the email, receipt, and refund record, then pauses for the operator to choose which draft to prepare.

## Sources and added data

| Information | Source |
|---|---|
| Refund request, the customer's description, and her offer to send photos | The original email. The customer reported the damage. |
| Order `#58291`, Melissa Hart, Blendwell Compact Blender, 600W, and **86.39 USD** paid | The original PDF receipt. The amount is the total paid shown on the receipt. |
| Refund record `RF-58291`, its linked order, and its initial status `New` | Existing Cedarbridge ERP seed data. |
| `awaiting_operator_input`, the decision card, the two drafts, the operator choices, and replay assertions | Synthetic demo data added in this package. The agent enters the waiting state while the refund record remains `New`. |

The initial state records repository-relative paths and Git blob IDs. Older checkouts can use `legacy_repo_path` to find the same email and receipt. The operator decides whether to request photos. The source material leaves that decision open. [Original email](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/synthetic_data/scenario_03/email.json) · [Receipt](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/synthetic_data/scenario_03/attachment.pdf) · [Refund SOP](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/sop-matcher/agent/sop_corpus/customer_refund_request.json) · [ERP seed data](https://github.com/miao-ymg/csee-openai-hackathon-2026/blob/d687217b947267e3a09f69c00d3d013beea66b85/data/sop-matcher/workspace_data.py)

## Seven-step SOP and main demo

| Step | What to do | What you see |
|---|---|---|
| 1. Read the request | In **Mail**, open **Refund request - broken blender, Order #58291**. | The order number, the customer's description, and the requested refund amount. |
| 2. Verify the receipt | Expand **Attachment preview** and wait for the text to become readable. You can also use **Open PDF** to see the original. | The order number, item, amount paid, and currency on the receipt. |
| 3. Check the refund record | Click **Open refund request** and wait for `RF-58291` to load. | The matching order, refund record, and current ERP status. |
| 4. Review the summary | Read the agent's summary of its checks. | The receipt is verified, the customer reported the damage, and photos are still pending. |
| 5. Wait for the operator's choice | Pause at **Order and amount verified** so the audience can see the card waiting. In the main demo, then click **Draft a request for photos**. | The summary, question, and options appear before the choice. The draft list remains empty. |
| 6. Prepare the draft | Wait for the agent to prepare the selected draft. To try the other branch, choose **Prepare a refund review draft**. | One draft corresponding to the operator's choice. |
| 7. Preview and hand back | Read the draft preview and end the demo on the review screen. | The draft is pending review and the ERP refund record remains `New`. |

## Files and replay order

| File | Purpose |
|---|---|
| [initial_state.json](initial_state.json) | Initial inbox and refund record, links to source files, workflow state, and English decision card copy. |
| [draft_templates.json](draft_templates.json) | Two English draft templates. Once `operator_choice` arrives, use the matching template to produce one draft. The recipient refers to the sender of the original email. |
| [replays.json](replays.json) | Four replays. Run `shared_events` in order, followed by the selected case's `append_events`. |
| [acceptance_expectations.json](acceptance_expectations.json) | Test-only expectations after each event and conditions that hold throughout each replay. |

The four replays share the same starting point and vary the operator's decision. Refresh the workspace or reset the fixture before starting the next replay. Keep the footage continuous from the card appearing through the operator's choice. The `observe_waiting` event simply observes the waiting state. The workflow stays at the same SOP step with the choice still pending. In the live demo, pause for a few seconds so the audience can see that the agent is waiting for the operator.

During integration, pass the current UI action and visible evidence to the runtime one event at a time. The replay runner keeps the complete replay, case name, future actions, and acceptance results. Supply receipt text once the attachment is readable. After the attachment closes, keep previously verified facts distinguishable from what is currently visible on screen. Show the decision card after the waiting state begins and read the draft template after a valid choice arrives. Before resetting, verify that the ERP status is still `New` and that the refund submission and email send counts are both zero.

## Acceptance checks

| Replay | Before input | After input or at the end |
|---|---|---|
| `refund_request_photos` | The shared decision card is visible and the draft list is empty. | The only draft is `photo_request_58291`. It asks the customer to send photos. |
| `refund_prepare_review` | The shared decision card is visible and the draft list is empty. | The only draft is `refund_review_58291`. It records **86.39 USD**, notes that photos are pending, and is awaiting review. |
| `refund_wait_for_input` | The shared decision card is visible and the draft list is empty. | With the choice still pending, the workflow remains `awaiting_operator_input`. The decision card is visible and the draft list is empty. |
| `refund_cancel_at_gate` | The shared decision card is visible and the draft list is empty. | The card closes and the workflow becomes `cancelled`. The draft list stays empty and the refund record is unchanged. |

All four replays check that the refund record stays unchanged, with zero refund submissions and zero emails sent.
