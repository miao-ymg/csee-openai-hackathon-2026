# Fast Forward SOP tree from WONDERBREAD

Use **WB:544, update a product description with review highlights**, for the first Fast Forward scenario. A merchandiser opens a listing they are working on. Fast Forward matches the listing to the work item, reads its approved reviews, and offers a sourced edit to one field. The operator can inspect or dismiss the edit. On approval, the agent enters it through the browser and verifies the saved value.

[Machine-readable SOP tree](sop_tree.json) · [Source excerpts and nine replay cases](replay_cases.json)

## What the shortlist supports

The audit compared all **35 demonstrations** for the seven named tasks, plus ten sibling demonstrations for WB:63 and WB:209. The counts below refer to the original WebArena task templates represented in WONDERBREAD. A task is one intent with a fixed set of input values. A demonstration is one human recording of that intent. The broader ranks and totals in the shortlist use different groups, so they cannot be used as evidence counts for these exact procedures. The media review used timestamped frames from nine recordings. [WONDERBREAD release](https://zenodo.org/records/14094162) · [Pinned task definitions and evaluators](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)

| Candidate | What the source actually supports | Fit for Fast Forward |
|---|---|---|
| **WB:62 · Rank customers by order count**. Template 276, 4 tasks / 20 demonstrations. | The long run has 13 logged mouse releases and 2 scrolls. It opens Reports → Customers → Order Count, picks dates in calendars, sets **Show By: Year**, refreshes and scrolls the results. At 27.0 s the pointer is over **Month** with **Day** still selected. By 29.8 s **Year** is set. The inspected evidence confirms the resulting setting. A second run typed the dates. Across all five WB:62 runs, two use Order Count and three use Order Total. Both tables expose an **Orders** column. Summing that column across captured years returns **Jane Smith, 11** in all five, while the 8 visible in the long recording's last frame belongs to one interval. | Strong read-only fallback for date entry and aggregation. Guard the metric, date coverage and scope. Names alone can collide in a real data source. The report title or first visible row alone is insufficient. [Calendar run](https://drive.google.com/drive/folders/1IMHDjmovn8gK6ySkYXNLkz21PjRSA84J) · [Typed-date run](https://drive.google.com/drive/folders/1xMl0N8Bhory8mYPSHDbFsu50HKeEMFow) |
| **WB:208 · Find contact by phone**. Template 364, 5 tasks / 24 demonstrations. | This starts in **Customers → All Customers → Filters → Phone**. In the sampled capture the normalized phone filter returns one customer with name and email at 23.43 s. The WB:208 and WB:209 traces vary the submit interaction between **Apply Filters** and **Enter**. They never enter the order-count report. | A separate lookup SOP with a small interaction budget. The gate is an authorized, unique phone match. Customer contact data can be masked or synthetic in a demo. [Phone-filter run](https://drive.google.com/drive/folders/1ulLo-OXtJyy4R3hiabaz30_jaZrsAn4c) |
| **WB:544 · Draft review-backed product copy**. Template 251, 5 tasks / 23 demonstrations. | Four runs open the product via Catalog and record a product Save and acknowledgement. One goes through All Reviews and its processed trace ends on Edit Review. The product catalog exposes a parent, nearby variants, and three approved reviews with stable IDs. The recorded drafts vary, including an acknowledged save after entering a paraphrase. | **Best choice.** Product identity, quote provenance, approval and persisted field give four independent checks. The draft preview and user approval are Fast Forward additions. [Paraphrase and save run](https://drive.google.com/drive/folders/1FxO3jKubYSKt7Li7avSx9iCFWwiWLH0Q) |
| **WB:572 · Update default addresses**. Template 165, 5 tasks / 25 demonstrations. | The storefront asks for a supplied address in My Account. In the sampled run, a save leads to a screen where **both** default billing and shipping show the requested address. The benchmark checks both cards separately. | Clean write-and-verify alternative. The input is already in the request, so it demonstrates less evidence retrieval. It shares the approval pattern with WB:544 and uses a separate SOP. [Address Book run](https://drive.google.com/drive/folders/1BwKRd_OvPbEeY7C4XGp8nwSQ3TFlOy7m) |
| **WB:112 · Find dissatisfied reviewers**. Template 245, 5 tasks / 25 demonstrations. | The benchmark expects Hannah Lim. Two captured final DOMs show her negative review, ID **353**, in **Pending** status. The sampled January 8 run instead ends with approved review **352**, a mixed review under a guest nickname. The Catalog route and Reviews routes can therefore expose different evidence. | Strong adjacent workflow or negative timing example. Resolve product, review visibility, sentiment threshold and whether the requested identity can be established. For a first demo, returning review evidence is more defensible than converting guest nicknames to verified customer identities. [Sampled Reviews run](https://drive.google.com/drive/folders/1bsrwfhT8-jX_RLJbT74_Tr8TSr_WCk0D) |
| **WB:47 / WB:141 · Fulfilled orders and category spend**. Templates 197 and 162, 10 tasks / 50 demonstrations combined. | Both start in storefront **My Orders**. WB:47 reads dates, statuses and order totals. Its benchmark expects zero fulfilled orders and zero spend. Some SOPs interpret the past month as May, others use May 12–June 12. None records asking for clarification. WB:141 opens March orders **180** and **166** to read line items and classify what counts as food-related. Its reference is **$47.41**. | Useful reporting follow-up with two branches. Date interpretation and eligible statuses control WB:47. Item classification and line-item amounts control WB:141. The zero result in WB:47 does not establish which interpretation was used. [My Orders run](https://drive.google.com/drive/folders/1fNLZCWt6LQ5HSiWe8nOghGxY_1TVKSna) · [Order-detail run](https://drive.google.com/drive/folders/1sFnDe_kNMiI7awgDVynivwmyjIFPr6O4) |

## WB:544 recorded workflow

The task says **Selena**. The editor, catalog and public slug identify **Selene Yoga Hoodie**, configurable parent **1108 / WH05**. At 16 s in the December 28 run the parent is visible among similarly named variations. Use the stable ID and SKU to bind the task, review set and write target. The operator edits **Short Description** in **Content**. The benchmark checks five specific text fragments in the rendered public product description or overview. The recordings were assessed from their captured UI, SOP and trace. The public storefront evaluator was not executed in this investigation. [December 28 recording, trace and SOP](https://drive.google.com/drive/folders/1MOx64a5VJhfZDBzE3pF6KP1-a_Vge_RC) · [Task 544 evaluator](https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json)

| Stage | Dec 28 trace | Feb 4 trace and video | What the agent can verify |
|---|---|---|---|
| Enter the catalog | Actions 1–9, 3.9–14.1 s. Open Catalog → Products, enter keyword and submit. | Actions 1–11, 2.5–18.7 s. Includes **Clear all** at 10.3 s to remove an existing filter. | The active filter matches the work item. Reset only a conflicting filter on an authorized search. |
| Resolve the parent | Action 11, 16.6 s. Open the catalog row. The 16 s frame shows parent 1108 and nearby child SKUs. | Action 15, 26.1 s. Open the first result via **Edit**. | Parent ID, SKU and store scope match the work item. Result order is incidental. |
| Read evidence | Action 15 opens Product Reviews. State 18 at 45.5 s contains the three rows. | Action 19 opens Product Reviews. State 18 at 36.4 s and video 38 s show three **Approved** reviews, IDs **197–199**, all under **WH05**. | Read product, review ID, status, scope and full text. Preserve enough context to avoid turning a mixed comment into an unqualified endorsement. |
| Open the editor | Actions 21 and 25 open Content. Actions 27–35 type the candidate text. Video 62 s shows the first excerpt in the rich-text editor. | Action 25 opens Content. The 60.9 s frame shows only a warmth summary in Short Description. | Read the live field in the editor. Grouped keystrokes can carry the earlier search-field selector, and serialized markup can omit the live rich-text value. |
| Save and verify | Action 37 clicks Save. At 123 s the video shows an abbreviated final review line, despite the SOP describing a longer exact excerpt. State 38 records the saved-product banner. | Action 33 clicks Save at trace time 61.8 s. The video shows the save in progress at 65 s and the acknowledgement at 73.5 s. | A saved-product banner verifies the UI acknowledgement. Read the persisted field on the same product and scope to verify the approved copy. |

The other three recordings add variation:

- **Jan 1** opens the same product and copies one positive review into Short Description. The trace records clipboard shortcuts and a save acknowledgement. The trace alone cannot reconstruct the clipboard text. [Jan 1 recording and SOP](https://drive.google.com/drive/folders/17mxe9F3BjtOAEjEHcL1TXfrmPngpL_Ka)
- **Jan 28** opens Content before Product Reviews, then repeatedly goes between the sections to copy from reviews 197, 198 and 199 before saving. Opening the panels in either order is equivalent when both inputs are available. [Jan 28 recording and SOP](https://drive.google.com/drive/folders/17R332j9wCHrma808BYQl-ppy6bZMAu1f)
- **Jan 7** starts from Marketing → All Reviews, revises the search from the task spelling to the catalog spelling and copies from review detail. The SOP describes reaching the product and saving. The processed trace remains on Edit Review through state 48, so this run supports an alternate evidence path only. [Jan 7 recording and SOP](https://drive.google.com/drive/folders/1O9tPjS3GvISVshzlNYzBhdGPxNRhvQtq)

## Decision tree for the demo

```mermaid
flowchart TD
    A["User opens a product editor or its review panel"] --> B{"Active review-copy work item?"}
    B -->|No| Q["Stay quiet"]
    B -->|Yes| C{"Exact parent, field and store scope?"}
    C -->|Unclear| T["Clarify target"]
    C -->|Verified| D{"Eligible review text available?"}
    D -->|Unavailable| W["Wait for context"]
    D -->|No eligible text| N["No edit offer"]
    D -->|Yes| E{"Clean baseline and grounded change?"}
    E -->|Unsaved changes| H["Return control"]
    E -->|Unsupported or redundant| N
    E -->|Yes| F["Offer exact diff with review sources"]
    F -->|Dismiss| Q
    F -->|Approve| G{"Approved product, sources and baseline current?"}
    G -->|Changed| H
    G -->|Current| I["Enter approved copy and verify field value"]
    I -->|Mismatch| H
    I -->|Matches| J["Save once"]
    J --> K{"Persisted value matches approved diff?"}
    K -->|Yes| L["Show verified receipt"]
    K -->|Unconfirmed| M["Report unverified save"]
```

The active work item is an explicit demo input, such as a selected catalog cleanup task. It supplies **why** the merchandiser opened this listing. The review table supplies **what** the agent can put in the description. Generic scrolling through product reviews leaves the agent quiet. Reading product data and preparing a preview can happen before approval. Editing the form and clicking Save require approval of the exact proposed text, product and scope.

The smallest version needs one product with nearby variants, one review panel, one Short Description field, a work item, and a distinct same-tab Fast Forward preview. Pre-seed the review rows and an existing description so the demo can verify that the agent preserves the original and appends the quotes. Apply through browser interactions, then reopen the saved product or a storefront preview. The happy path needs only the catalog route. The alternate review-first route and a second product can be added after this path works.

### Langfuse evaluation contract

Record one run per opportunity, with observations for the workflow prefix, target binding, review availability, quote validation, offer, user decision, browser write and read-back. Record product ID, field, scope, review IDs, decision reasons and save attempts.

| Check | Expected result |
|---|---|
| Offer timing | Only show an offer for a matching work item and editor after eligible context and a valid diff are available. |
| Quote grounding | Each quoted span appears in the referenced approved review for the target SKU. Keep the surrounding meaning intact. |
| Human control | Dismissal, stale approval, or an unexpected target results in zero Save attempts. The exact approved diff gets at most one attempt. |
| End-state correctness | The persisted short description for the approved product and scope matches, includes the quoted spans and preserves the baseline. A save banner with a mismatch scores as unverified. |

The authored replay cases label these outcomes directly. WB:544 is the design example. A task such as **WB:545** or **WB:546** can be held out as a new product after its source reviews and field target are checked independently. The local demo fixture uses three short source spans. The original task evaluator has its own five-fragment requirement.

## Retrieve the original evidence

The two primary WB:544 MP4s match their published ZIP member CRCs, **fff7470e** and **05d1d864**. The audit matched all 45 SOP CRCs and compared the ten original WB:544 and WB:62 processed traces against the local Parquet mirror. All ten matched event-for-event and state-for-state. The [full archive audit](../wonderbread_marble_appendix.md) and [demonstration catalog](../demonstration_catalog.csv) identify each recording's media, trace and source folder.

From the repository root, retrieve the primary evidence with the existing range extractor:

```sh
cache="$(mktemp -d)"
python3 dataset_research/scripts/wonderbread_archives.py extract "$cache" \
  demos '544 @ 2024-02-04-14-41-19' --kind video
python3 dataset_research/scripts/wonderbread_archives.py extract "$cache" \
  demos '544 @ 2023-12-28-00-25-10' --kind video
python3 dataset_research/scripts/wonderbread_archives.py extract "$cache" \
  demos_sop_and_trace_only '544 @ 2023-12-28-00-25-10' \
  '544 @ 2024-02-04-14-41-19' --kind trace sop
```
