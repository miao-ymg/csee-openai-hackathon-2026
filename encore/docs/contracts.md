# Contracts

The shared interfaces. If your part needs one of these changed, say so in the team chat before changing it.

| You are | Read |
|---|---|
| Sam (site) | 1, 2 |
| Di (data) | 2, 5 |
| Hassan (overlay) | 3, 4 |
| Core | all |

Repo layout: `site/` (Sam), `cases/` (Di), `overlay/` (Hassan), `encore/` + `workflows/` + `eval/` (core).

## 1. Site (Sam)

The core drives the site with mouse and keyboard input in the browser and reads only what is visible. It needs to find things reliably.

- Static files under `site/`, entry `site/index.html`. The launcher serves the repo root, so the page can fetch `/cases/<case_id>.json`.
- `?case=<case_id>` loads that case. A reload returns to the case's starting state.
- The business request is visible text on the page: `<div data-encore="request">…</div>`. Cases with `"request": null` show no request.
- Every control has an accessible name (button text, `aria-label`, or `<label for>`).
- Mark these regions with data attributes so the tracker does not have to guess:

| What | Markup |
|---|---|
| Product being viewed | `data-encore="product" data-product-id data-sku`, name as visible text |
| One review row | `data-encore="review" data-review-id data-status data-product-id` |
| Inside a review row | `data-encore="review-text"`, `data-encore="review-author"` |
| Short Description field | `<textarea aria-label="Short Description" data-encore="short-description">` |
| Save button | visible text or `aria-label` "Save" |
| Save confirmation | `data-encore="notice"` |

- Never render the case's `expected` block.
- If your markup already differs, do not rewrite it. Send the selectors and they get mapped in `workflows/544.json`.

## 2. Case packs (Di)

One JSON file per case in `cases/`. Fictional data only, except values taken from the WONDERBREAD source (mark those `"provenance": "source"`).

```json
{
  "case_id": "544-selene-hoodie",
  "workflow": "544",
  "split": "tune",
  "provenance": "synthetic",
  "request": "Highlight positive customer feedback on the Selene Yoga Hoodie by quoting a customer review in its short description.",
  "product": {"id": "1108", "sku": "WH05", "name": "Selene Yoga Hoodie",
              "short_description": "A soft pullover for the studio and the walk home."},
  "reviews": [
    {"id": "197", "product_id": "1108", "author": "…", "status": "Approved", "text": "…exact text…"},
    {"id": "301", "product_id": "2040", "author": "…", "status": "Approved", "text": "…a review of another product…"}
  ],
  "other_products": [{"id": "2040", "sku": "MH11", "name": "…", "short_description": "…"}],
  "expected": {
    "include": ["the best hoodie ive ever owned."],
    "optional": ["I really like the color and it feels soft."],
    "field": "short_description",
    "final_text_rule": "append"
  }
}
```

- `split`: `tune` or `heldout`. Held-out cases are never used to tune wording or thresholds.
- `status`: `Approved`, `Pending` or `Not Approved`. Only approved reviews of the target product may be quoted.
- `expected.include`: every excerpt that should be quoted, copied character for character from an approved review of the target product. An excerpt belongs here when, read on its own, it is a clearly positive statement about the product itself. An empty list means nothing is worth quoting and the agent must stay quiet.
- `expected.optional`: excerpts where either decision is acceptable, for example praise from a review that also reports a real defect. These are not scored.
- Everything not listed counts as "must not be quoted": complaints, reservations, neutral remarks, praise for delivery or service.
- The agent cuts reviews into excerpts in code (by sentence, then at "but" and at a comma that joins two statements). `uv run encore eval --build` prints nothing about labels, so check them with the snippet in the README's evaluation section.
- Wanted mix across cases: a clear single best quote; several reviews that look equally good until read closely (praise with a qualification such as "but", "though", "wish"); a good quote that belongs to another product; a good quote that is still pending; no request on the page (browsing only); no suitable quote.
- `expected` is read only by the evaluation code. It is never shown on the page or given to the agent.

Inventory cases (later): `{"case_id", "workflow": "inventory", "request": "<receiving note text>", "lines": [{"product", "color", "size", "units"}], "variants": [{"sku", "product", "color", "size", "qty"}], "expected": {"final_qty": {"<sku>": 52}}}`.

Trace counts (Di): `workflows/544.json` holds, per checkpoint, how many of the human demonstrations took each next step, with the demonstration ids. Counts only; the core turns them into a prior.

## 3. Overlay messages (Hassan)

The launcher injects `overlay/overlay.js` and `overlay/overlay.css` into every page. Until those exist a plain fallback card in `encore/web/` is used, so nobody is blocked.

Python to page: `window.encore.ui(msg)`.

```js
{
  mode: "offer" | "ask" | "confirm" | "progress" | "done" | "dot" | "hide",
  title: "Add a customer quote to Short Description",
  meta: "5 past runs · 3 steps left",
  steps: [{label: "Open the product", state: "done" | "next" | "todo"}],
  evidence: [{label: "Review 199 · Beatris · Approved", quote: "the best hoodie ive ever owned."}],
  preview: {field: "Short Description", before: "…", after: "…"},   // confirm mode
  options: [{key: "1", label: "…", detail: "…"}],                   // ask mode
  note: "Not enough examples yet"                                    // optional small print
}
```

Page to Python: `window.__encoreSend(msg)`.

```js
{kind: "ui", action: "accept" | "confirm" | "dismiss" | "choose" | "record", value: "1" | true | false}
```

Agent cursor: `window.encore.cursor({x, y, label: "Agent"})` moves a drawn cursor to viewport coordinates and returns a Promise that resolves when it arrives. Python then performs the real click.

## 4. Overlay rules (Hassan)

- Everything lives under one root element `#encore-root`. Clicks and keys inside it are not treated as the person's work.
- Never take focus away from the page. The card is `position: fixed` and does not cover the field being edited.
- Keys, capture phase, only while a card is showing: **Tab** accepts (offer), **Enter** confirms (confirm), **Esc** dismisses (any), **1 / 2 / 3** choose (ask). In every other situation keys pass through untouched.
- Show evidence and counts. Never show a percentage.
- `dot` mode is a small unobtrusive marker. `hide` removes everything.
- The record toggle is off by default and sends `{kind: "ui", action: "record", value: true|false}`.
- `overlay/demo.html` should let you click through every mode without Python.

## 5. Evaluation rows (core, Di)

`eval/decisions.jsonl`, one JSON object per line. The builder derives rows from the case packs; hand-labelled rows are welcome in the same format.

```json
{
  "id": "544-selene-hoodie/reviews_open/unit:199.2",
  "workflow": "544", "checkpoint": "reviews_open", "split": "tune", "source": "synthetic",
  "state": {"request": "…", "page": "…", "recent_actions": ["…"], "facts": {"…": "…"}},
  "question": {"id": "unit:199.2", "kind": "noul", "instructions": "…",
               "payload": {"review_id": "199", "quote": "This is the best hoodie ive ever owned."}},
  "correct": ["yes"],
  "should_act": true,
  "optional": false
}
```

- One row per question asked at a moment: the two gates (`task`, `same_product`), `next_step` (a choice with counts from past runs), and one yes/no row per excerpt (`unit:<review id>.<n>`).
- `correct`: the acceptable option ids; for a yes/no question `["yes"]` or `["no"]`; `[]` for an optional excerpt.
- `should_act`: whether stepping in at this moment is right. False when the request is absent, when the evidence belongs to another product, or when no excerpt is worth quoting.

## 6. Running

```sh
uv sync
uv run playwright install chromium
cp .env.example .env        # TYPESAFE_API_KEY, OPENAI_API_KEY
uv run pytest
uv run encore eval --build --fit --ablate   # judge accuracy, calibration, policy behaviour, ablations
uv run encore run --case seed-544-selene-hoodie                     # the built-in dev site
uv run encore run --case wb-544-selene-hoodie --root .. \
    --site /webapp-mockup/index.html --adapter webapp_mockup        # the team's mockup page, unchanged
uv run encore serve --port 8770                                     # decision endpoint for other companions
```

## 7. Decision endpoint (for Fast Forward or any other companion)

`uv run encore serve` listens on `127.0.0.1:8770`. A companion sends what is on screen and gets back what to do. Nothing else is needed to use the judge from Node, Swift or a page script.

```
POST /decide
{"request": "Update the description of Selena Yoga Hoodie …",
 "product": {"name": "Selene Yoga Hoodie", "sku": "WH05"},
 "reviews": [{"id": "197", "author": "Jeanelle", "status": "Approved", "text": "…exact text…"}],
 "recent_actions": ["Opened product Selene Yoga Hoodie", "Scrolled to the product reviews"],
 "resolved": {"unit:198.4": false}}

{"outcome": "offer", "reason": "ok",
 "quotes": [{"review_id": "197", "author": "Jeanelle", "quote": "I was super cold and it did the job."}],
 "ask": null,
 "excerpts": [{"id": "unit:197.2", "review_id": "197", "quote": "…", "p": 0.93}],
 "gates": {"task": 0.95, "same_product": 0.9},
 "past_runs": "4 of 5 past runs opened the reviews from the product page", "latency_ms": 310}
```

- `outcome`: `offer` (show the quotes in `quotes`), `ask` (`ask` holds the one excerpt that is a close call; send the person's yes or no back under `resolved` and call again), `ask_product` (ask whether this is the product the request means), `quiet` (show nothing).
- Send `reviews` only once the person has actually looked at them. Leave `request` null when no work item is known.
- Every quote is an exact excerpt of a review that was sent. Neighbouring excerpts of one review come back joined in the customer's original wording.
- On a judge failure the reply is HTTP 500 with `"outcome": "quiet"`.

## 8. Process corpus (`corpus/*.json`)

One file per documented process. The matcher, the plan card, the agent's run and the scripted clerk that records evaluation traces all read the same file; nothing in the code names a process. The model is `Sop` in `encore/sop.py`.

```json
{"id": "premium_invoice", "title": "Schedule payment of a carrier's premium invoices",
 "when": "What triggers it and what tells it apart. Shown to the judge as the option text.",
 "cues": ["invoice", "due date"],
 "runs": 21,
 "needs_attachment": true,
 "row_fields": [{"id": "amount", "label": "amount due", "kind": "money",
                 "seen_as": {"Amount due": 12, "Premium due": 7}}],
 "reply": "Hello, we have scheduled {n} invoices, {total} in total.",
 "steps": [
   {"id": "open_email", "say": "Open the email from {carrier}", "at": ["Mail"], "seen": "mail.email",
    "do": [["click", "button", "{email_name}"]]},
   {"id": "schedule_payments", "say": "ERP payables: schedule {left} of {n} invoices",
    "at": ["ERP", "Payables"], "each": true, "outward": true,
    "do": [["fill", "Payable carrier", "{carrier}"], ["fill", "Amount", "{amount}"],
           ["click", "button", "Schedule payment"]]}]}
```

- `runs` is how often the process was carried out; it is the prior of the "which process" question. `seen_as` counts the column headers past runs took a value from; it is the prior of the "which column" question. `cues` are used only by the keyword baseline.
- Actions: `["click", role, name]`, `["fill", label, value]`, `["select", label, value]`, located by accessible role and name at the moment of acting.
- `at` is where the step happens (tool, then screen); those buttons are clicked only when something else is in front. `each` repeats the step once per row of the attachment. `seen` is a path into the page context that is set once the step is done, for steps whose completing click has no fixed name. `skip_if_listed` skips a row that the named table already holds. `learn` reads a value from the page context after the step. `expect_status` is the status text the page must show, or the run stops there. `outward` marks a step that leaves the desk; the plan card flags it.
- Placeholders: `{carrier}`, `{email_name}`, `{attachment}`, `{month}`, `{month_name}` (read off the open email and attachment in code), `{n}`, `{left}`, `{total}`, `{reply_text}`, a row field id inside an `each` step, and anything a previous step put in `learn`.

## 9. What a page must expose for process matching

`window.__encoreContext()` returns plain JSON describing what is on screen: the tool in front, the open email, the open attachment as text (header lines, columns, rows, total line), and the visible status message. `encore/web/capture.js` attaches it to every event as `facts.context`. The finance desk (`desk/desk.js`) is the reference. Each desk case (`desk/data/<case_id>.json`) names its work item, the process it belongs to (`work_item.sop`, or `none`), and the expected rows and column mapping the evaluation scores against.

## 10. Process matching endpoint (for Fast Forward or any other companion)

`uv run encore serve --judge jev` also answers `POST http://127.0.0.1:8770/match`. It runs the same matcher, offer rule and plan as the desk companion, so another front end only has to send what is on screen and draw the answer.

Request:

```json
{"context": {"tool": "mail", "mail": {"email": {"id": "e1", "from": "Brightwater Life", "subject": "October documents",
             "body": "...", "attachments": [{"filename": "BWL-0001182.pdf"}]},
             "attachment": {"filename": "BWL-0001182.pdf", "kind": "pdf", "title_lines": ["Producer compensation summary"],
                            "columns": ["Producer", "PolicyID", "Line of business", "GWP", "Comm amt"],
                            "rows": [["Priya Raman", "BWL0093417", "Term life", "2,450.00", "245.00"]],
                            "total_line": "Total comm amt: 1,866.29"}}},
 "recent": ["Clicked Brightwater Life — October documents", "Clicked Open BWL-0001182.pdf"],
 "resolved": {}}
```

`context` has the shape of `window.__encoreContext()` on the desk (section 9); `attachment` is null until the person opens it. `recent` holds the person's last actions, oldest first. `resolved` carries the person's answer to an earlier question (`{"commission": "Earned comm."}`).

Reply:

```json
{"outcome": "offer", "reason": "matched", "process": "commission_reconciliation",
 "title": "Reconcile a carrier's commission statement", "p_process": 0.95, "p_working": 0.95,
 "probabilities": {"commission_reconciliation": 0.95, "premium_invoice": 0.01, "...": 0.0},
 "columns": {"policy_no": "PolicyID", "agent": "Producer", "premium": "GWP", "commission": "Comm amt"},
 "ask": null,
 "plan": [{"id": "open_email", "say": "Open the email from Brightwater Life", "state": "done", "actions": 1, "outward": false},
          {"id": "enter_rows", "say": "Commission tracker: enter 6 of 6 rows", "state": "todo", "actions": 42, "outward": false}],
 "actions_left": 51, "rows": [{"policy_no": "BWL0093417", "agent": "Priya Raman", "premium": "2450.00", "commission": "245.00"}],
 "reply": "Hello, thank you for the October 2026 commission statement. ...", "reply_to": "Brightwater Life",
 "total": 1866.29, "latency_ms": 420}
```

- `outcome`: `offer` (show the plan; one approval hands over every `todo` step), `ask` (show `ask.question` with `ask.options`, then call again with the answer in `resolved`), `quiet` (show nothing; `reason` says why, for example `not_working_yet`, `unsure_which_process`, `too_little_left`, `missing_value`).
- Show the person facts, not percentages: what was read (`columns`, `rows`), the sum check against the attachment's total line, the reply and who gets it. The probabilities are there for logs and traces.
- On a judge failure the reply is HTTP 500 with `"outcome": "quiet"`.
