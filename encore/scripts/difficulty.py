"""How hard is the desk task? Numbers behind docs/difficulty.md.

Usage: python3 scripts/difficulty.py   (reads saved outputs only, runs no model)

Writes out/figures/difficulty.png and prints the tables.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUES = {p.stem: json.loads(p.read_text())["cues"] for p in sorted((ROOT / "corpus").glob("*.json"))}
CASES = {d["case_id"]: d for d in (json.loads(p.read_text()) for p in sorted((ROOT / "desk/data").glob("*.json")))}
TRACES = {(r["case"], r["k"]): r for r in map(json.loads, open(ROOT / "eval/traces.jsonl"))}
RUNS = {
    ("original", "stub"): "out/match_stub.json",
    ("original", "model"): "out/match_openai_v5.json",
    ("fresh", "stub"): "out/match_stub_fresh.json",
    ("fresh", "model"): "out/match_openai_fresh_v5.json",
}
MATCH = {key: json.loads((ROOT / path).read_text()) for key, path in RUNS.items()}


def rate(hits: list[bool]) -> dict:
    return {"n": len(hits), "acc": round(sum(hits) / len(hits), 3) if hits else None}


def work_email(case: dict) -> dict:
    return next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])


# ---------------------------------------------------------------- 1. phase of each moment
def phase(row: dict) -> str:
    """email: attachment not open yet; opened: the click that opened it; later: any click after that."""
    if not row["state"].get("open_attachment"):
        return "email only"
    prev = TRACES.get((row["case"], row["k"] - 1))
    return "attachment opened" if prev is None or not prev["state"].get("open_attachment") else "later clicks"


PHASES = ["email only", "attachment opened", "later clicks"]


def moments(key):
    for m in MATCH[key]["moments"]:
        yield m, TRACES[(m["case"], m["k"])]


def phase_table() -> dict:
    out = {}
    for (group, judge), match in MATCH.items():
        gate = match["thresholds"]["gate"]
        proc, work, work_gate = defaultdict(list), defaultdict(list), defaultdict(list)
        for m, row in moments((group, judge)):
            ph = phase(row)
            if row["sop"] != "none" and row["clear"]:
                proc[ph].append(m["top"] == row["sop"])
                proc["all"].append(m["top"] == row["sop"])
            work[ph].append((m["p_working"] >= 0.5) == row["clear"])
            work_gate[ph].append((m["p_working"] >= gate) == row["clear"])
        out[(group, judge)] = {
            "process": {ph: rate(v) for ph, v in proc.items()},
            "working_at_half": {ph: rate(v) for ph, v in work.items()},
            "working_at_gate": {ph: rate(v) for ph, v in work_gate.items()},
        }
    return out


# ---------------------------------------------------------------- 2. cue words in the case text
def hits(text: str, cues: list[str]) -> list[str]:
    low = text.lower()
    return [c for c in cues if c.lower() in low]


def stub_pick(text: str) -> str | None:
    """The process with the most cue hits, or None when nothing hits or two processes tie."""
    counts = sorted(((len(hits(text, c)), sop) for sop, c in CUES.items()), reverse=True)
    if counts[0][0] == 0 or counts[0][0] == counts[1][0]:
        return None
    return counts[0][1]


def leakage() -> dict:
    out = {}
    for group in ("original", "fresh"):
        rows = []
        for cid, case in CASES.items():
            is_fresh = case["split"] == "fresh"
            sop = case["work_item"]["sop"]
            if is_fresh != (group == "fresh") or sop == "none":
                continue
            e = work_email(case)
            att = e["attachments"][0] if e["attachments"] else {"columns": [], "title_lines": []}
            parts = {"subject": e["subject"], "body": e["body"],
                     "headers": " | ".join(att.get("columns", []) + att.get("title_lines", []))}
            right = {p: hits(t, CUES[sop]) for p, t in parts.items()}
            wrong = {p: sum(len(hits(t, c)) for s, c in CUES.items() if s != sop) for p, t in parts.items()}
            rows.append({"case": cid, "sop": sop, "right": right, "wrong": wrong,
                         "pick_subject": stub_pick(parts["subject"]) == sop,
                         "pick_email": stub_pick(parts["subject"] + " " + parts["body"]) == sop,
                         "pick_headers": stub_pick(parts["headers"]) == sop})
        n = len(rows)
        used = {c for r in rows for p in r["right"].values() for c in p}
        all_cues = sum(len(c) for c in CUES.values())
        out[group] = {
            "cases": n,
            **{f"{p}_has_right_cue": round(sum(bool(r["right"][p]) for r in rows) / n, 3)
               for p in ("subject", "body", "headers")},
            **{f"{p}_right_cues_mean": round(sum(len(r["right"][p]) for r in rows) / n, 2)
               for p in ("subject", "body", "headers")},
            **{f"{p}_wrong_cues_mean": round(sum(r["wrong"][p] for r in rows) / n, 2)
               for p in ("subject", "body", "headers")},
            "stub_right_from_subject": round(sum(r["pick_subject"] for r in rows) / n, 3),
            "stub_right_from_email": round(sum(r["pick_email"] for r in rows) / n, 3),
            "stub_right_from_headers": round(sum(r["pick_headers"] for r in rows) / n, 3),
            "distinct_right_cues_used": len(used), "cue_list_size": all_cues,
            "per_case": rows,
        }
    return out


# ---------------------------------------------------------------- 3. per kind
FRESH_KINDS = {
    "plain": lambda w, c: not (w.get("hard") or w.get("misleading") or w.get("ambiguous") or w.get("unseen_header")
                               or "typo" in c or "thread" in c),
    "lookalike subject": lambda w, c: bool(w.get("misleading")),
    "vague subject": lambda w, c: "vague" in c,
    "unseen header": lambda w, c: bool(w.get("unseen_header")),
    "two candidate columns": lambda w, c: bool(w.get("ambiguous")),
    "typo or thread": lambda w, c: "typo" in c or "thread" in c,
    "detour": lambda w, c: bool(w.get("detour")),
    "not work": lambda w, c: w["sop"] == "none",
}


def kinds() -> dict:
    out = {}
    for judge in ("stub", "model"):
        match = MATCH[("fresh", judge)]
        runs = {r["case"]: r for r in match["handover"]["fresh"]["runs"]}
        proc = defaultdict(list)
        for m, row in moments(("fresh", judge)):
            if row["sop"] != "none" and row["clear"]:
                proc[row["case"]].append(m["top"] == row["sop"])
        table = {}
        for kind, test in FRESH_KINDS.items():
            ids = [c for c, d in CASES.items() if d["split"] == "fresh" and test(d["work_item"], c)]
            p = [h for c in ids for h in proc.get(c, [])]
            right = sum(1 for c in ids if (runs[c]["right"] if runs[c]["should"] else runs[c]["offer_at"] is None))
            table[kind] = {"cases": len(ids), "process": rate(p), "handover_right": right,
                           "questions": sum(runs[c]["questions"] for c in ids),
                           "wrong_offers": sum(1 for c in ids if runs[c]["wrong"])}
        out[judge] = table
    return out


def robustness() -> dict:
    s = json.loads((ROOT / "out/robustness/summary.json").read_text())
    return {judge: {k: {"n": v["n"], "right": v["right"], "acc": v["acc"]} for k, v in s[f"{judge}_verdict"]["per_kind"].items()}
            | {"originals": {k: s[f"{judge}_verdict"]["originals"][k] for k in ("n", "right", "acc")}}
            for judge in ("stub", "openai")}


def columns_and_handover() -> dict:
    out = {}
    for (group, judge), match in MATCH.items():
        for split, probs in match["probabilities"].items():
            h = match["handover"][split]
            out[f"{group}/{judge}/{split}"] = {
                "process_top1": round(probs["process"]["top1"], 3), "process_n": probs["process"]["n"],
                "working_top1": round(probs["working"]["top1"], 3),
                "column_top1": round(probs["column"]["top1"], 3), "column_n": probs["column"]["n"],
                "column_unseen_top1": round(probs["column (unseen header)"]["top1"], 3),
                "column_unseen_n": probs["column (unseen header)"]["n"],
                "should": h["should_hand_over"], "right": h["right"], "wrong": h["wrong"], "missed": h["missed"],
                "questions": h["questions"], "share": round(h["share"], 3)}
            if "gate" in match:
                out[f"{group}/{judge}/{split}"]["gate"] = match["gate"][split]
    return out


# ---------------------------------------------------------------- figure
def figure(ph: dict, kd: dict, rb: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    stub_c, model_c = "#9aa5b1", "#2f6db5"
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw={"width_ratios": [1, 1, 1.25]}, layout="constrained")
    for ax, group, title in ((axes[0], "original", "Original cases (tune + held-out)"),
                             (axes[1], "fresh", "Fresh cases")):
        x = range(len(PHASES))
        for i, (judge, color, label) in enumerate((("stub", stub_c, "keyword stub"), ("model", model_c, "OpenAI judge"))):
            vals = [ph[(group, judge)]["process"].get(p, {}).get("acc") or 0 for p in PHASES]
            ns = [ph[(group, judge)]["process"].get(p, {}).get("n", 0) for p in PHASES]
            bars = ax.bar([j + (i - 0.5) * 0.38 for j in x], vals, 0.38, color=color, label=label)
            for b, v, n in zip(bars, vals, ns):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.0%}", ha="center", fontsize=8)
        ax.set_xticks(list(x), [f"{p.replace(' ', chr(10), 1)}\n(n={ph[(group, 'stub')]['process'].get(p, {}).get('n', 0)})"
                               for p in PHASES],
                      fontsize=8)
        ax.set_ylim(0, 1.1)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("process top-1 on clear moments")
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=9, loc="outside upper center", ncol=2)

    ax = axes[2]
    rows = [("fresh: plain", kd["stub"]["plain"], kd["model"]["plain"]),
            ("fresh: lookalike subject", kd["stub"]["lookalike subject"], kd["model"]["lookalike subject"]),
            ("fresh: vague subject", kd["stub"]["vague subject"], kd["model"]["vague subject"]),
            ("fresh: unseen header", kd["stub"]["unseen header"], kd["model"]["unseen header"]),
            ("fresh: detour", kd["stub"]["detour"], kd["model"]["detour"])]
    labels, sv, mv = [], [], []
    for name, s, m in rows:
        labels.append(f"{name} (handover, {s['cases']} cases)")
        sv.append(s["handover_right"] / s["cases"])
        mv.append(m["handover_right"] / m["cases"])
    for name, key in (("refusal", "negation"), ("lookalike keywords", "lookalike"), ("paraphrase", "paraphrase"),
                      ("number format", "number_format")):
        s, m = rb["stub"][key], rb["openai"][key]
        labels.append(f"rewrites: {name} (verdict, {s['n']})")
        sv.append(s["acc"])
        mv.append(m["acc"])
    y = list(range(len(labels)))[::-1]
    ax.barh([v + 0.19 for v in y], sv, 0.38, color=stub_c)
    ax.barh([v - 0.19 for v in y], mv, 0.38, color=model_c)
    for yy, a, b in zip(y, sv, mv):
        ax.text(a + 0.01, yy + 0.19, f"{a:.0%}", va="center", fontsize=7)
        ax.text(b + 0.01, yy - 0.19, f"{b:.0%}", va="center", fontsize=7)
    ax.set_yticks(y, labels, fontsize=8)
    ax.set_xlim(0, 1.15)
    ax.set_xlabel("share right")
    ax.set_title("Where it gets hard", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    path = ROOT / "out/figures/difficulty.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)


def main() -> None:
    ph, lk, kd, rb, ch = phase_table(), leakage(), kinds(), robustness(), columns_and_handover()
    print("== process top-1 and gate by phase (clear moments for process)")
    for key, t in ph.items():
        print(key)
        for q in ("process", "working_at_half", "working_at_gate"):
            print(f"  {q:<17}", {p: t[q].get(p) for p in PHASES + (['all'] if q == 'process' else [])})
    print("== cue words")
    for g, t in lk.items():
        print(g, {k: v for k, v in t.items() if k != "per_case"})
    print("== fresh kinds")
    for judge, t in kd.items():
        for k, v in t.items():
            print(f"  {judge:<6}{k:<22}", v)
    print("== robustness (verdict)")
    for judge, t in rb.items():
        print(" ", judge, t)
    print("== columns and handover")
    for k, v in ch.items():
        print(" ", k, v)
    figure(ph, kd, rb)


if __name__ == "__main__":
    main()
