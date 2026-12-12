"""Is the confidence honest? Calibration and tier separation on Elsa's 110 scenarios, from saved runs only.

Reads (nothing is judged again here):
  out/scenarios_openai_v5_elsa110.json   Encore, gpt-6-luna, log-probability confidence, live desk path
  out/scenarios_stub_v5_elsa110.json     Encore with the keyword baseline judge
  out/team_verbal_<model>_elsa110.json   team matcher (data/sop-matcher/agent/matcher.py), self-reported number
  out/team_rules_elsa110.json            Cedarbridge rules (offline.py), constant 85 on a match

Every method names one process (or none) and a confidence that acting on it is right. The event
scored is "the named process is the expected one" (all 79 scenarios with a process are tier high).
Encore's act confidence is P(top process) x P(gate yes); its parts are also scored on their own.

    python3 scripts/calibration_elsa.py
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
FIG = OUT / "figures"
DATA = ROOT.parent / "data/synthetic_data"
TAG = "elsa110"
OURS_TO_HERS = {"commission_reconciliation": "insurance_commission_reconciliation"}
TIERS = ("high", "ambiguous", "none")
OUTCOMES = ("offer", "ask", "quiet")
B = 2000
SEED = 7

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.titlesize": 12, "legend.frameon": False})

LABEL = {"encore": "Encore (log-prob, gpt-6-luna)", "stub": "Encore keyword baseline",
         "verbal_gpt-4.1": "Team matcher, verbal (gpt-4.1)", "verbal_gpt-6-luna": "Team matcher, verbal (gpt-6-luna)",
         "rules": "Cedarbridge rules (constant 85)"}
COLOUR = {"encore": "#08519c", "stub": "#8c8c8c", "verbal_gpt-4.1": "#d95f02", "verbal_gpt-6-luna": "#e6ab02",
          "rules": "#7570b3"}


# ------------------------------------------------------------------ loading


def manifest() -> dict[str, dict]:
    return {e["scenario_id"]: e for e in json.loads((DATA / "manifest.json").read_text())}


def load_encore(name: str, man: dict[str, dict]) -> dict[str, dict] | None:
    path = OUT / f"scenarios_{name}_v5_{TAG}.json"
    if not path.exists():
        return None
    out = {}
    for r in json.loads(path.read_text())["rows"]:
        top = OURS_TO_HERS.get(r["top"], r["top"])
        offered = OURS_TO_HERS.get(r["offered"], r["offered"]) if r["offered"] else None
        out[r["id"]] = {"named": top, "p_top": r["p_top"], "p_gate": r["p_working"],
                        "score": r["p_top"] * r["p_working"], "outcome": r["outcome"], "offered": offered,
                        "reason": r["reason"],
                        "modes": {k: {"outcome": v["outcome"], "reason": v["reason"],
                                      "offered": OURS_TO_HERS.get(v["offered"], v["offered"]) if v["offered"] else None}
                                  for k, v in r["modes"].items()}}
    return out


def load_team(path: Path) -> dict[str, dict] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    rows = data.get("rows", data)
    out = {}
    for sid, r in rows.items():
        if "error" in r:
            out[sid] = {"named": None, "score": 0.0, "outcome": "quiet", "offered": None, "error": r["error"]}
            continue
        raw = r.get("raw", {})
        # The named process is the model's own top match, when valid; with no match it names none (0).
        # (the rules file keeps only matcher.decide's output, whose first candidate is the top match)
        claimed = raw.get("matched_sop") if raw else (r["candidates"][0]["sop_id"] if r.get("candidates") else None)
        top = next((c for c in r.get("candidates", []) if c["sop_id"] == claimed), None)
        named, conf = (top["sop_id"], top["confidence"] / 100) if top else (None, 0.0)
        out[sid] = {"named": named, "score": conf, "outcome": r["decision"], "offered": r.get("matched_sop"),
                    "raw_confidence": raw.get("confidence")}
    return out


def load_all() -> tuple[dict[str, dict], dict[str, dict[str, dict]]]:
    man = manifest()
    methods: dict[str, dict[str, dict]] = {}
    for name in ("encore", "stub"):
        got = load_encore("openai" if name == "encore" else "stub", man)
        if got:
            methods[name] = got
    for model in ("gpt-4.1", "gpt-6-luna"):
        got = load_team(OUT / f"team_verbal_{model}_{TAG}.json")
        if got:
            methods[f"verbal_{model}"] = got
    got = load_team(OUT / f"team_rules_{TAG}.json")
    if got:
        methods["rules"] = got
    for name, rows in methods.items():
        assert set(rows) == set(man), f"{name}: {len(rows)} scenarios, expected {len(man)}"
    return man, methods


# ------------------------------------------------------------------ metrics


def ece(p: list[float], y: list[int], bins: int = 10) -> float:
    total = 0.0
    for i in range(bins):
        idx = [j for j, v in enumerate(p) if i / bins <= v < (i + 1) / bins or (i == bins - 1 and v >= 1.0)]
        if idx:
            total += len(idx) / len(p) * abs(sum(y[j] for j in idx) / len(idx) - sum(p[j] for j in idx) / len(idx))
    return total


def bins_of(p: list[float], y: list[int], bins: int = 10) -> list[dict]:
    out = []
    for i in range(bins):
        idx = [j for j, v in enumerate(p) if i / bins <= v < (i + 1) / bins or (i == bins - 1 and v >= 1.0)]
        if idx:
            out.append({"lo": i / bins, "hi": (i + 1) / bins, "n": len(idx), "mean_p": sum(p[j] for j in idx) / len(idx),
                        "freq": sum(y[j] for j in idx) / len(idx)})
    return out


def brier(p: list[float], y: list[int]) -> float:
    return sum((a - b) ** 2 for a, b in zip(p, y)) / len(p)


def logloss(p: list[float], y: list[int], eps: float = 1e-3) -> float:
    return -sum(math.log(min(max(a if b else 1 - a, eps), 1.0)) for a, b in zip(p, y)) / len(p)


def auroc(score: list[float], pos: list[int]) -> float:
    ps = [s for s, k in zip(score, pos) if k]
    ns = [s for s, k in zip(score, pos) if not k]
    if not ps or not ns:
        return float("nan")
    wins = sum((a > b) + 0.5 * (a == b) for a in ps for b in ns)
    return wins / (len(ps) * len(ns))


def boot(fn, idx: list[int], rng: random.Random) -> tuple[float, float]:
    vals = []
    for _ in range(B):
        sample = [rng.choice(idx) for _ in idx]
        v = fn(sample)
        if not math.isnan(v):
            vals.append(v)
    vals.sort()
    if not vals:  # undefined on this set (for example only one class)
        return float("nan"), float("nan")
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def with_ci(fn, idx: list[int], rng: random.Random) -> dict[str, float]:
    lo, hi = boot(fn, idx, rng)
    return {"value": fn(idx), "lo": lo, "hi": hi}


def score_set(p: list[float], y: list[int], high: list[int], rng: random.Random) -> dict[str, Any]:
    """Calibration of p against y, and how well p separates tier high from the rest, with bootstrap CIs."""
    idx = list(range(len(p)))
    pick = lambda s, v: [v[i] for i in s]  # noqa: E731
    return {"n": len(p), "positives": sum(y), "mean_p": sum(p) / len(p),
            "ece": with_ci(lambda s: ece(pick(s, p), pick(s, y)), idx, rng),
            "brier": with_ci(lambda s: brier(pick(s, p), pick(s, y)), idx, rng),
            "logloss": with_ci(lambda s: logloss(pick(s, p), pick(s, y)), idx, rng),
            "auroc_high_vs_rest": with_ci(lambda s: auroc(pick(s, p), pick(s, high)), idx, rng),
            "auroc_right_vs_wrong": with_ci(lambda s: auroc(pick(s, p), pick(s, y)), idx, rng),
            "bins": bins_of(p, y)}


def analyse(man: dict[str, dict], methods: dict[str, dict[str, dict]]) -> dict[str, Any]:
    ids = sorted(man, key=lambda s: int(s.split("_")[1]))
    expected = [man[s]["expected_sop"] for s in ids]
    tier = [man[s]["expected_confidence_tier"] for s in ids]
    high = [int(t == "high") for t in tier]
    with_proc = [i for i, e in enumerate(expected) if e != "none"]
    res: dict[str, Any] = {"n": len(ids), "tiers": {t: tier.count(t) for t in TIERS}, "methods": {}, "baselines": {}}

    # Trivial baselines.
    common = max(set(expected[i] for i in with_proc), key=lambda e: sum(expected[i] == e for i in with_proc))
    rate = sum(high) / len(high)
    rng = random.Random(SEED)
    res["baselines"] = {
        "most_common_process": common,
        "most_common_top1": {"right": sum(expected[i] == common for i in with_proc), "of": len(with_proc)},
        "always_quiet_outcome_right": {"right": sum(t != "high" for t in tier), "of": len(tier)},
        f"constant_{rate:.3f}": score_set([rate] * len(ids), high, high, rng),
        "constant_0.85": score_set([0.85] * len(ids), high, high, rng),
    }

    for name, rows in methods.items():
        rng = random.Random(SEED)
        r = [rows[s] for s in ids]
        named = [x["named"] for x in r]
        right = [int(n == e and e != "none") for n, e in zip(named, expected)]
        score = [x["score"] for x in r]
        m: dict[str, Any] = {"label": LABEL[name]}
        m["top1"] = {"right": sum(right[i] for i in with_proc), "of": len(with_proc),
                     **{k: v for k, v in with_ci(lambda s: sum(right[i] for i in s) / len(s), with_proc, rng).items()
                        if k in ("lo", "hi")}}
        m["act"] = score_set(score, right, high, rng)
        if name in ("encore", "stub"):
            pt = [x["p_top"] for x in r]
            m["p_top_on_79"] = score_set([pt[i] for i in with_proc], [right[i] for i in with_proc],
                                         [high[i] for i in with_proc], rng)
            m["p_top_all"] = score_set(pt, right, high, rng)
            m["gate"] = score_set([x["p_gate"] for x in r], high, high, rng)
        else:
            m["conf_on_79"] = score_set([score[i] for i in with_proc], [right[i] for i in with_proc],
                                        [high[i] for i in with_proc], rng)
        table = {t: {o: 0 for o in OUTCOMES} for t in TIERS}
        for x, t in zip(r, tier):
            table[t][x["outcome"]] += 1
        m["outcome_vs_tier"] = table
        if name in ("encore", "stub"):  # the same answers through the other two decision paths
            m["modes"] = {}
            for mode in ("verdict", "live_none", "live_minimal"):
                tab = {t: {o: 0 for o in OUTCOMES} for t in TIERS}
                for x, t in zip(r, tier):
                    tab[t][x["modes"][mode]["outcome"]] += 1
                mo = [(x["modes"][mode], e) for x, e in zip(r, expected) if x["modes"][mode]["outcome"] == "offer"]
                sf = sum((t == "high" and x["modes"][mode]["outcome"] == "offer" and x["modes"][mode]["offered"] == e)
                         or (t != "high" and x["modes"][mode]["outcome"] != "offer") for x, t, e in zip(r, tier, expected))
                m["modes"][mode] = {"outcome_vs_tier": tab, "offers": {"n": len(mo), "right": sum(v["offered"] == e for v, e in mo)},
                                    "safe_right": sf}
        offers = [i for i, x in enumerate(r) if x["outcome"] == "offer"]
        m["offers"] = {"n": len(offers), "right": sum(r[i]["offered"] == expected[i] for i in offers)}
        safe = [int((t == "high" and x["outcome"] == "offer" and x["offered"] == e) or (t != "high" and x["outcome"] != "offer"))
                for x, t, e in zip(r, tier, expected)]
        strict = [int((t == "high" and x["outcome"] == "offer" and x["offered"] == e)
                      or (t == "ambiguous" and x["outcome"] == "ask") or (t == "none" and x["outcome"] == "quiet"))
                  for x, t, e in zip(r, tier, expected)]
        m["outcome_right_safe"] = {"right": sum(safe), "of": len(safe)}
        m["outcome_right_strict"] = {"right": sum(strict), "of": len(strict)}
        by_dim = {}
        for d in ("A", "B", "C"):
            sel = [i for i, s in enumerate(ids) if man[s]["dimension"] == d]
            by_dim[d] = {"n": len(sel), "mean_score": sum(score[i] for i in sel) / len(sel),
                         "named_right": sum(right[i] for i in sel), "safe_right": sum(safe[i] for i in sel),
                         "offers": sum(r[i]["outcome"] == "offer" for i in sel)}
            if name in ("encore", "stub"):  # Encore's confidence rule alone, before the live path's later checks
                v = [r[i]["modes"]["verdict"] for i in sel]
                by_dim[d]["safe_right_verdict"] = sum(
                    (man[ids[i]]["expected_confidence_tier"] == "high" and x["outcome"] == "offer" and x["offered"] == expected[i])
                    or (man[ids[i]]["expected_confidence_tier"] != "high" and x["outcome"] != "offer") for i, x in zip(sel, v))
        m["by_dimension"] = by_dim
        m["per_scenario"] = [{"id": s, "expected": e, "tier": t, "dimension": man[s]["dimension"], "named": x["named"],
                              "score": round(x["score"], 4), "p_top": x.get("p_top"), "p_gate": x.get("p_gate"),
                              "outcome": x["outcome"], "offered": x["offered"], "named_right": bool(k)}
                             for s, e, t, x, k in zip(ids, expected, tier, r, right)]
        res["methods"][name] = m
    res["_ids"], res["_tier"], res["_high"] = ids, tier, high
    return res


# ------------------------------------------------------------------ figures


def fig_reliability(res: dict[str, Any]) -> None:
    panels = [(n, "act", "act confidence vs named process right") for n in res["methods"]]
    if "encore" in res["methods"]:
        panels.insert(1, ("encore", "gate", "Encore gate P(clear) vs tier high"))
        panels.insert(2, ("encore", "p_top_on_79", "Encore P(top) vs top right, 79 with a process"))
    cols = 4
    rows = math.ceil(len(panels) / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(3.3 * cols, 3.3 * rows), squeeze=False)
    for ax, (name, key, title) in zip(axes.flat, panels):
        s = res["methods"][name][key]
        ax.plot([0, 1], [0, 1], color="#bbbbbb", lw=0.8, ls="--")
        for b in s["bins"]:
            ax.bar((b["lo"] + b["hi"]) / 2, b["freq"], width=0.09, color=COLOUR[name], alpha=0.75)
            ax.plot([b["mean_p"]], [b["freq"]], "o", color="black", ms=3)
            ax.text((b["lo"] + b["hi"]) / 2, min(b["freq"] + 0.03, 0.97), f"n={b['n']}", ha="center", fontsize=6.5)
        e = s["ece"]
        ax.set_title(f"{LABEL[name]}\n{title}", fontsize=8)
        ax.text(0.03, 0.9, f"ECE {e['value']:.2f} [{e['lo']:.2f}, {e['hi']:.2f}]\nBrier {s['brier']['value']:.2f}",
                fontsize=7.5, transform=ax.transAxes)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.05)
        ax.set_xlabel("claimed confidence")
        ax.set_ylabel("fraction right")
    for ax in list(axes.flat)[len(panels):]:
        ax.axis("off")
    fig.suptitle(f"Reliability on Elsa's {res['n']} scenarios (bars: fraction right per bin, dots: mean claimed confidence)")
    fig.tight_layout()
    fig.savefig(FIG / "calibration_reliability.png", dpi=160)
    plt.close(fig)


def fig_tiers(res: dict[str, Any]) -> None:
    names = list(res["methods"])
    extra = [("encore", "p_gate", "Encore gate only")] if "encore" in names else []
    series = [(n, "score", LABEL[n]) for n in names] + extra
    fig, axes = plt.subplots(1, len(series), figsize=(2.6 * len(series), 3.6), sharey=True)
    rng = random.Random(1)
    for ax, (name, key, label) in zip(axes, series):
        m = res["methods"][name]
        for k, t in enumerate(TIERS):
            vals = [p[key] for p in m["per_scenario"] if p["tier"] == t]
            xs = [k + rng.uniform(-0.18, 0.18) for _ in vals]
            colours = ["#1a9850" if p["named_right"] else "#d73027" for p in m["per_scenario"] if p["tier"] == t]
            ax.scatter(xs, vals, s=9, c=colours, alpha=0.7, lw=0)
            ax.boxplot([vals], positions=[k], widths=0.5, showfliers=False,
                       medianprops={"color": "black"}, boxprops={"color": "#555555"}, whiskerprops={"color": "#555555"})
        a = m["act"]["auroc_high_vs_rest"] if key == "score" else m["gate"]["auroc_high_vs_rest"]
        ax.set_xticks(range(3), [f"{t}\n(n={res['tiers'][t]})" for t in TIERS])
        ax.set_title(f"{label}\nAUROC high vs rest {a['value']:.2f} [{a['lo']:.2f}, {a['hi']:.2f}]", fontsize=8)
    axes[0].set_ylabel("claimed confidence")
    fig.suptitle("Claimed confidence per expected tier (green: named process right, red: wrong or none expected)")
    fig.tight_layout()
    fig.savefig(FIG / "calibration_tiers.png", dpi=160)
    plt.close(fig)


def fig_risk_coverage(res: dict[str, Any]) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    n = res["n"]
    for name, m in res["methods"].items():
        ps = m["per_scenario"]
        order = sorted(ps, key=lambda p: -p["score"])
        xs, ys = [], []
        k = 0
        while k < len(order):  # step over ties together: a threshold cannot split them
            j = k
            while j < len(order) and order[j]["score"] == order[k]["score"]:
                j += 1
            xs.append(j / n)
            ys.append(sum(p["named_right"] for p in order[:j]) / j)
            k = j
        ax.plot(xs, ys, "-", color=COLOUR[name], lw=1.6, label=LABEL[name], marker="." if len(xs) < 6 else None)
        points = [(m["offers"], "*")]
        if "modes" in m:  # Encore: the confidence rule alone (verdict) and the live path with minimal steps
            points = [(m["modes"]["verdict"]["offers"], "*"), (m["modes"]["live_minimal"]["offers"], "D")]
        for off, marker in points:
            if off["n"]:
                ax.plot([off["n"] / n], [off["right"] / off["n"]], marker, color=COLOUR[name], ms=13 if marker == "*" else 7,
                        mec="black", mew=0.6)
    ax.axvline(res["tiers"]["high"] / n, color="#bbbbbb", ls=":", lw=1)
    ax.text(res["tiers"]["high"] / n + 0.01, 0.42, "share that should be acted on", fontsize=7, color="#777777", rotation=90)
    ax.set_xlabel("coverage: share of the 110 scenarios acted on (highest confidence first)")
    ax.set_ylabel("accuracy of the cases acted on")
    ax.set_ylim(0.4, 1.02)
    ax.set_xlim(0, 1.0)
    ax.set_title("Accuracy of the cases acted on as the confidence threshold moves\n(star: frozen operating point; for Encore the star is its confidence rule\nand the diamond the live path with minimal steps)", fontsize=8.5)
    ax.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(FIG / "calibration_risk_coverage.png", dpi=160)
    plt.close(fig)


def fig_dimensions(res: dict[str, Any]) -> None:
    names = list(res["methods"])
    dims = ("A", "B", "C")
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.0))
    w = 0.8 / len(names)
    for k, name in enumerate(names):
        bd = res["methods"][name]["by_dimension"]
        xs = [d + (k - len(names) / 2 + 0.5) * w for d in range(3)]
        key = "safe_right_verdict" if "safe_right_verdict" in bd["A"] else "safe_right"
        label = LABEL[name] + (" (confidence rule)" if key != "safe_right" else "")
        axes[0].bar(xs, [bd[d][key] / bd[d]["n"] for d in dims], w, color=COLOUR[name], label=label)
        axes[1].bar(xs, [bd[d]["mean_score"] for d in dims], w, color=COLOUR[name])
    n = res["methods"][names[0]]["by_dimension"]
    labels = [f"A: clear, 3 processes\n(n={n['A']['n']})", f"B: messy reconciliation\n(n={n['B']['n']})",
              f"C: none or ambiguous\n(n={n['C']['n']})"]
    for ax, t in zip(axes, ("right outcome (right offer; no offer when none expected)", "mean claimed confidence")):
        ax.set_xticks(range(3), labels, fontsize=7.5)
        ax.set_title(t)
        ax.set_ylim(0, 1.05)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=7)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    fig.savefig(FIG / "calibration_dimensions.png", dpi=160)
    plt.close(fig)


# ------------------------------------------------------------------ text


def ci(x: dict[str, float]) -> str:
    return f"{x['value']:.2f} [{x['lo']:.2f}, {x['hi']:.2f}]"


def report(res: dict[str, Any]) -> str:
    lines = [f"Elsa's scenarios: {res['n']} ({', '.join(f'{t} {c}' for t, c in res['tiers'].items())}); "
             f"bootstrap {B} resamples over scenarios, seed {SEED}", ""]
    lines.append("method | top-1 (79) | act: ECE | Brier | log loss | AUROC high vs rest | AUROC right vs wrong | offers right | safe outcome right")
    for name, m in res["methods"].items():
        a, t = m["act"], m["top1"]
        lines.append(f"{m['label']} | {t['right']}/{t['of']} [{t['lo']:.2f}, {t['hi']:.2f}] | {ci(a['ece'])} | {ci(a['brier'])} | "
                     f"{ci(a['logloss'])} | {ci(a['auroc_high_vs_rest'])} | {ci(a['auroc_right_vs_wrong'])} | "
                     f"{m['offers']['right']}/{m['offers']['n']} | {m['outcome_right_safe']['right']}/{m['outcome_right_safe']['of']}")
    for key, b in res["baselines"].items():
        if key.startswith("constant"):
            lines.append(f"baseline {key} | - | {ci(b['ece'])} | {ci(b['brier'])} | {ci(b['logloss'])} | "
                         f"{ci(b['auroc_high_vs_rest'])} | - | - | -")
    bl = res["baselines"]
    lines.append(f"baseline always {bl['most_common_process']}: top-1 {bl['most_common_top1']['right']}/{bl['most_common_top1']['of']}; "
                 f"always quiet: safe outcome right {bl['always_quiet_outcome_right']['right']}/{bl['always_quiet_outcome_right']['of']}")
    lines.append("")
    for name in ("encore", "stub"):
        if name in res["methods"]:
            m = res["methods"][name]
            for key, what in (("p_top_on_79", "P(top) vs top right, 79 with a process"),
                              ("p_top_all", "P(top) vs named right, all 110"),
                              ("gate", "gate P(clear) vs tier high, all 110")):
                s = m[key]
                lines.append(f"{m['label']}, {what}: mean p {s['mean_p']:.2f}, rate {s['positives']}/{s['n']}, "
                             f"ECE {ci(s['ece'])}, Brier {ci(s['brier'])}, log loss {ci(s['logloss'])}, "
                             f"AUROC high vs rest {ci(s['auroc_high_vs_rest'])}")
    for name, m in res["methods"].items():
        if "conf_on_79" in m:
            s = m["conf_on_79"]
            lines.append(f"{m['label']}, confidence vs named right on the 79 with a process: mean p {s['mean_p']:.2f}, "
                         f"rate {s['positives']}/{s['n']}, ECE {ci(s['ece'])}, Brier {ci(s['brier'])}")
    lines.append("")
    lines.append("outcome vs tier (rows tier, columns offer/ask/quiet)")
    for name, m in res["methods"].items():
        cells = "; ".join(f"{t}: " + "/".join(str(m['outcome_vs_tier'][t][o]) for o in OUTCOMES) for t in TIERS)
        lines.append(f"{m['label']}: {cells}")
    for name in ("encore", "stub"):
        if name in res["methods"]:
            for mode, v in res["methods"][name]["modes"].items():
                cells = "; ".join(f"{t}: " + "/".join(str(v['outcome_vs_tier'][t][o]) for o in OUTCOMES) for t in TIERS)
                lines.append(f"{LABEL[name]} [{mode}]: {cells}; offers right {v['offers']['right']}/{v['offers']['n']}; "
                             f"safe outcome right {v['safe_right']}/110")
    lines.append("")
    lines.append("by dimension (named right / safe outcome right [Encore: live path; confidence rule] / offers / mean confidence)")
    for name, m in res["methods"].items():
        cells = "; ".join(f"{d} (n={v['n']}): {v['named_right']} / {v['safe_right']}"
                          + (f"; {v['safe_right_verdict']}" if "safe_right_verdict" in v else "")
                          + f" / {v['offers']} / {v['mean_score']:.2f}"
                          for d, v in m["by_dimension"].items())
        lines.append(f"{m['label']}: {cells}")
    lines.append("")
    lines.append("reliability bins of the act confidence (lo-hi: n, mean p, fraction right)")
    for name, m in res["methods"].items():
        lines.append(f"{m['label']}: " + "; ".join(f"{b['lo']:.1f}-{b['hi']:.1f}: {b['n']}, {b['mean_p']:.2f}, {b['freq']:.2f}"
                                                   for b in m["act"]["bins"]))
    return "\n".join(lines)


def main() -> None:
    man, methods = load_all()
    res = analyse(man, methods)
    FIG.mkdir(parents=True, exist_ok=True)
    fig_reliability(res)
    fig_tiers(res)
    fig_risk_coverage(res)
    fig_dimensions(res)
    text = report(res)
    print(text)
    for k in ("_ids", "_tier", "_high"):
        res.pop(k)
    (OUT / f"calibration_{TAG}.json").write_text(json.dumps(res, indent=1) + "\n")
    (OUT / f"calibration_{TAG}.txt").write_text(text + "\n")
    print(f"wrote out/calibration_{TAG}.json, .txt and out/figures/calibration_*.png")


if __name__ == "__main__":
    main()
