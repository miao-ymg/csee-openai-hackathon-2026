# Workflow shortlist

**Pending-order follow-up** offers the strongest combined demo. It has a clearly recognizable moment to help, a meaningful reason to ask for approval, genuine GUI actions and a verifiable receipt. The closest alternative is **sales-order reports**, where the evaluation can be more deterministic and the interaction has a smaller approval surface. **Marble's invoice desk** is the fallback with the least environment setup.

| Rank | Workflow | Score | Evidence and why it placed here |
|---:|---|---:|---|
| 1 | Pending-order follow-up | 94 | IDs 494 and 495 have eight human recordings. The strongest handoff plus exact order/text checks. Intent sensing and simulation UI take additional work. |
| 2 | Relative-date sales-order reports | 87 | IDs 704, 705 and 707 have 15 human recordings for one report type. Clear date and route oracle, with lighter trust and handoff requirements. |
| 3 | Overdue invoice follow-up | 82 | Two synthetic branches and a reusable offline fixture. The small synthetic seed limits stronger generalization claims. |
| 4 | Summarize product reviews | 78 | 50 captures across ten positive/negative template tasks. Many variants and rich source evidence, with more subjective success criteria. |
| 5 | Bestselling products and brands | 77 | 35 captures across seven report tasks. Same route can conceal different user intents. Brand aggregation adds setup. |

## How to read the scores

The challenge weights are feasibility 20%, proactive fit 20%, evaluation and ground truth 15%, human demonstration availability 10%, meaningful handoffs 10%, demo clarity 10%, genuine computer use 5%, variant generalization 5%, and novelty/commercial relevance 5%. Scores are judgments on a 1–5 scale, weighted by score divided by five. A **1** indicates weak evidence or a major constraint, **3** a plausible but conditional fit, and **5** a strong fit for the hackathon. Scores are prioritization estimates. They do not measure app performance or winning odds.

A demonstration score of five reflects multiple relevant human captures with meaningful variants, regardless of the spread of annotators. A one is appropriate for source sets consisting only of synthetic rollouts or structured test cases. The CSV lists representative task IDs and verified human records behind those IDs. Group totals in this document can be larger. Use the rank-order of the candidate list to break exact ties.

| Workflow | Feasibility / proactive fit | Evaluation / data | Handoff and presentation | Depth, variants and use |
|---|---|---|---|---|
| Pending order | 4/5. Fixture and browser work, but a natural, high-value decision point. | 5/5. Exact output and receipt checks with two true source variants and multiple captures. | 5/5. Edit, clarify, approve and verify are clear on screen. | 5/4/4. Multiple visible steps and business fit, with limited source breadth. |
| Sales report | 5/4. One form and repeatable outcome, but a blank form leaves period intent open. | 5/5. Deterministic dates and route with strong repeated coverage. | 3/4. Clarification matters, and the possible outcomes are low stakes. | 4/5/3. Real GUI steps and many date/type variants with a narrower commercial pitch. |
| Invoice | 5/5. Supplied fixture and useful timing after reading a reply. | 4/1. Visible receipts with two explicitly synthetic recordings. | 5/4. Branch choice and approval are meaningful. | 4/3/3. Two form paths and only two provided cases. |
| Reviews | 4/4. Browser fixture is small, and a loaded SKU is a plausible cue. | 3/5. Many human recordings, with partial text references and subjective claim coverage. | 3/4. Evidence makes a clear demo, with lightweight read-only handoffs. | 4/5/4. Genuine review navigation across multiple SKUs and useful merchant context. |
| Bestsellers | 4/4. A single report needs a visible brand mapping to support two goals. | 4/5. Answers and repeated demonstrations can check outcomes. | 3/3. Clarifying the report dimension is useful. Visible payoff is modest. | 4/4/3. Real filters and varied periods, with a narrower workflow. |

Twenty evidence-linked candidates and the per-criterion judgments are in [ranked_workflows.csv](ranked_workflows.csv). [Proposals and exact demonstration records](top_5_project_proposals.md) · [Recommendation and build gates](final_recommendation.md)
