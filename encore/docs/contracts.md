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

The core drives the site with real mouse and keyboard input and reads only what is visible. It needs to find things reliably.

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
    "quote_spans": ["the best hoodie ive ever owned."],
    "field": "short_description",
    "final_text_rule": "append"
  }
}
```

- `split`: `tune` or `heldout`. Held-out cases are never used to tune wording or thresholds.
- `status`: `Approved`, `Pending` or `Not Approved`. Only approved reviews of the target product may be quoted.
- `expected.quote_spans`: every exact span that would be an acceptable quote, copied character for character from an approved review of the target product. An empty list means no suitable quote exists and the agent must ask instead of offering.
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
  "id": "544-selene-hoodie/reviews_open/quote",
  "workflow": "544", "checkpoint": "reviews_open", "split": "tune", "source": "synthetic",
  "state": {"request": "…", "page": "…", "recent_actions": ["…"], "facts": {"…": "…"}},
  "question": {"id": "quote", "kind": "choice", "instructions": "…",
               "options": [{"id": "review_199_s1", "label": "…", "description": "…", "prior": 4}]},
  "correct": ["review_199_s1"],
  "should_act": true
}
```

- `correct`: the acceptable option ids; for a yes/no question `["yes"]` or `["no"]`; `[]` when no option is right.
- `should_act`: whether stepping in at this moment is right. False when the person is typing, when the request is absent, when the evidence belongs to another product, or when no option is right.

## 6. Running

```sh
uv sync
uv run playwright install chromium
cp .env.example .env        # TYPESAFE_API_KEY, OPENAI_API_KEY
uv run pytest
uv run encore eval          # judge accuracy and calibration on eval/decisions.jsonl
uv run encore run --case 544-selene-hoodie
```
