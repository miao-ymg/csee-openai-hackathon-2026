LINK TO LANGFUSE PROJECT: https://cloud.langfuse.com/project/cmxkod7vw016mad0jyokwuy3d





# Team Con-Fusion · Make It Hackathon

This repository contains Team Con-Fusion’s browser-based task autocomplete
prototypes for [Marble’s Make It Hackathon](https://github.com/marble-company/make-it-hackathon).

## Cedarbridge ERP

Cedarbridge ERP is a local practice workspace for insurance brokerage
operations. It connects a shared inbox with commission reconciliation,
accounts payable, and refund requests. The commission workflow supports
manual editing and assistant proposals that an operator can accept, edit,
or reject. Once approved, the assistant uses the browser UI to save the
statement and independently reads back the saved revision and policy rows.

### Quick start

Use Python 3.10 or later and an installed copy of Google Chrome. The following
commands install the local dependencies and start the demo from the repository
root.

```sh
python3 -m pip install pypdf playwright
python3 -B data/sop-matcher/local_demo.py
```

In the new Chrome window, open **Mail → November 2026 Commission
Statement → Open reconciliation → Policy Lines** to try manual entry.
For an assisted run, open **Agency production and commission summary |
Nov 2026** and review the proposed policy lines before selecting **Accept**.

The demo uses fictional email and PDF fixtures and a local matcher. Changes
survive page reloads during a run. Restarting the launcher reseeds the
workspace. The local demo requires no API credentials.

### Verification

```sh
python3 -B -m unittest discover -s data/sop-matcher/agent
python3 -B data/sop-matcher/langfuse_eval/run_eval.py --offline
python3 -B data/sop-matcher/local_demo.py --replay
```

The offline replay checks ten labeled examples. The Chrome replay checks
module navigation, retained filters, manual and assisted saves, stale
approval, and readback after an acknowledged save.

[Cedarbridge ERP guide](data/sop-matcher/README.md)

## Other prototypes

- [Fast Forward](fast%20forward/README.md) contains the invoice desk and
  catalog companion demos.
- [Encore](encore/README.md) contains a decision engine and browser companion
  for finance desk handovers and the WONDERBREAD catalog workflow.
