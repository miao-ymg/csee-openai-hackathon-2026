"""Live path on Elsa's scenarios, before and after the fixes, per half of eval/elsa_split.json.

Before: the saved out/scenarios_openai_v5_elsa110.json, live path as it was (her processes without
steps). After: out/scenarios_openai_v5_elsa_<half>_fix.json, scored once with the final code.

A fill is counted wrong when a value lands in a column that cannot hold it: none of her statements
has an agent column (checked over all 110), so any agent fill is wrong; a premium or commission
mapped to a column whose values are not money, or a commission column whose values are not below
the premium column's on every row, is wrong; a policy number mapped to a money column is wrong.

    uv run python scripts/elsa_livepath.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from encore.scenarios import load_scenarios  # noqa: E402

TIERS = ("high", "ambiguous", "none")
MONEY = re.compile(r"^-?\(?\$?-?[\d,]+\.\d{2}\)?$")


def money(v: str) -> float | None:
    v = str(v).replace("USD", "").strip()
    if not MONEY.match(v.replace(" ", "")):
        return None
    neg = v.startswith("-") or v.startswith("(")
    x = float(re.sub(r"[^\d.]", "", v))
    return -x if neg else x


def wrong_fills(mapping: dict[str, str], attachment: dict | None) -> list[str]:
    if not mapping or not attachment:
        return []
    cols, rows = attachment["columns"], attachment["rows"]

    def values(field: str) -> list[str]:
        i = cols.index(mapping[field]) if mapping.get(field) in cols else None
        return [r[i] for r in rows if i is not None and i < len(r)]

    bad = []
    if "agent" in mapping:
        bad.append("agent")
    for f in ("premium", "commission"):
        if f in mapping and any(money(v) is None for v in values(f)):
            bad.append(f)
    if "premium" in mapping and "commission" in mapping and "premium" not in bad and "commission" not in bad:
        pairs = list(zip(values("premium"), values("commission")))
        if any(abs(money(c)) >= abs(money(p)) for p, c in pairs if money(p) and money(c)):
            bad.append("commission/premium swapped")
    if "policy_no" in mapping and any(money(v) is not None for v in values("policy_no")):
        bad.append("policy_no")
    return bad


def table(rows: list[dict], mode_of, scenarios: dict) -> dict:
    out = {t: {"offer_right": 0, "offer_wrong": 0, "ask": 0, "quiet": 0} for t in TIERS}
    fills = []
    for r in rows:
        m = mode_of(r)
        t = r["tier"]
        if m["outcome"] == "offer":
            out[t]["offer_right" if m["offered"] == r["expected"] else "offer_wrong"] += 1
            bad = wrong_fills(m.get("columns") or {}, scenarios[r["id"]]["context"]["mail"]["attachment"])
            if bad:
                fills.append((r["id"], bad))
        else:
            out[t][m["outcome"]] += 1
    return {"by_tier": out, "wrong_fills": fills, "n": len(rows)}


def fmt(name: str, t: dict) -> str:
    cells = "; ".join(f"{tier}: right {v['offer_right']}, wrong {v['offer_wrong']}, ask {v['ask']}, quiet {v['quiet']}"
                      for tier, v in t["by_tier"].items() if sum(v.values()))
    return f"{name} (n={t['n']}): {cells}; wrong fills {len(t['wrong_fills'])} {t['wrong_fills'] or ''}"


def main() -> None:
    split = json.loads((ROOT / "eval/elsa_split.json").read_text())
    scenarios = {s["id"]: s for s in load_scenarios()}
    before = json.loads((ROOT / "out/scenarios_openai_v5_elsa110.json").read_text())["rows"]
    lines, res = [], {}
    for half in ("dev", "test"):
        ids = set(split[half])
        rows = [r for r in before if r["id"] in ids]
        res[f"{half}_before"] = table(rows, lambda r: r["modes"]["live_none"], scenarios)
        lines.append(fmt(f"{half}, before (live path, her processes without steps)", res[f"{half}_before"]))
        res[f"{half}_before_minimal"] = table(rows, lambda r: r["modes"]["live_minimal"], scenarios)
        lines.append(fmt(f"{half}, before but with her steps (the old stand-in)", res[f"{half}_before_minimal"]))
        path = ROOT / f"out/scenarios_openai_v5_elsa_{half}_fix.json"
        if path.exists():
            after = json.loads(path.read_text())["rows"]
            res[f"{half}_after"] = table(after, lambda r: r["modes"]["live_minimal"], scenarios)
            lines.append(fmt(f"{half}, after (all fixes)", res[f"{half}_after"]))
            reasons = {}
            for r in after:
                m = r["modes"]["live_minimal"]
                if m["outcome"] != "offer" and r["tier"] == "high":
                    reasons[m["reason"]] = reasons.get(m["reason"], 0) + 1
            lines.append(f"  {half} after: why high cases got no offer: {reasons}")
        lines.append("")
    text = "\n".join(lines)
    print(text)
    (ROOT / "out/elsa_livepath.txt").write_text(text + "\n")
    (ROOT / "out/elsa_livepath.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
