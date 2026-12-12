"""Command line: `encore eval`, `encore run`, `encore stats`."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> None:
    """Read KEY=VALUE lines from .env without overriding what is already set."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            if value.strip():
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def fitted_path(judge_name: str, kind: str = "") -> Path:
    """Fitted settings per judge; `kind` is "desk" for the process matcher, empty for task 544."""
    return ROOT / f"eval/fitted_{kind + '_' if kind else ''}{judge_name}.json"


def load_fitted(judge_name: str, kind: str = ""):
    from encore.evalset import Thresholds
    from encore.judge import PoolConfig

    path = fitted_path(judge_name, kind)
    if path.exists():
        data = json.loads(path.read_text())
        return PoolConfig(**data["pool"]), Thresholds(**data["thresholds"])
    return PoolConfig(), Thresholds()


async def cmd_eval(args: argparse.Namespace) -> None:
    from encore import evalset
    from encore.judge import PoolConfig, make_judge

    if args.build or not evalset.EVAL_PATH.exists():
        rows = evalset.build()
        evalset.save(rows)
        print(f"built {len(rows)} rows from {len(evalset.load_cases())} cases -> {evalset.EVAL_PATH.relative_to(ROOT)}")
    rows = evalset.load()
    judge = make_judge(args.judge)
    cfg, thresholds = load_fitted(judge.name)

    decisions = await evalset.judge_rows(judge, rows, cfg)
    if args.fit:
        cfg, thresholds, info = evalset.fit(rows, decisions)
        decisions = evalset.repool_all(rows, decisions, cfg)
        fitted_path(judge.name).write_text(
            json.dumps({"pool": cfg.model_dump(), "thresholds": thresholds.model_dump(), "fit": info}, indent=2) + "\n")
        print(f"fitted on tune split: pool a={cfg.a} b={cfg.b}, calibration scale={cfg.cal_scale} shift={cfg.cal_shift}, "
              f"gate={thresholds.gate} include={thresholds.include} exclude={thresholds.exclude}")

    rep = evalset.report(rows, decisions, thresholds)
    print(evalset.format_report(judge.name, rep))
    latency = sorted(d.latency_ms for d in decisions.values())
    print(f"\nmedian judge call {latency[len(latency) // 2]:.0f} ms over {len(latency)} questions")
    if getattr(judge, "calibrated", True) is False:
        print("WARNING: this judge returned no log-probabilities; its distributions are not calibrated.")

    (ROOT / "out").mkdir(exist_ok=True)
    (ROOT / f"out/eval_{judge.name}.json").write_text(json.dumps(
        {"pool": cfg.model_dump(), "thresholds": thresholds.model_dump(), "report": rep,
         "decisions": {k: v.model_dump() for k, v in decisions.items()}}, indent=2))

    if args.ablate:
        variants = [
            ("full", cfg, []),
            ("no calibration", cfg.model_copy(update={"cal_scale": 1.0, "cal_shift": 0.0}), None),
            ("no prior from past runs", cfg.model_copy(update={"a": 0.0}), None),
            ("no order averaging", cfg.model_copy(update={"order_average": False}), []),
            ("no recent actions", cfg, ["recent_actions"]),
            ("no visible request", cfg, ["request"]),
            ("no request, no actions", cfg, ["request", "recent_actions"]),
        ]
        print(f"\n{'ablation':<26}{'top-1':>7}{'Brier':>8}{'logloss':>9}{'right':>7}{'wrong':>7}{'asks':>6}{'missed':>8}")
        for name, variant_cfg, drop in variants:
            if name == "full":
                d = decisions
            elif drop is None:  # only the arithmetic after the judge changes: no new model call
                d = evalset.repool_all(rows, decisions, variant_cfg)
            else:
                d = await evalset.judge_rows(judge, rows, variant_cfg, drop=drop)
            m = evalset.probability_metrics(rows, d)["all"]
            p = evalset.policy_metrics(rows, d, thresholds)
            print(f"{name:<26}{m['top1']:>7.2f}{m['brier']:>8.3f}{m['log_loss']:>9.3f}{p['offers_right']:>7}{p['offers_wrong']:>7}{p['asks']:>6}{p['missed']:>8}")

    aclose = getattr(judge, "aclose", None)
    if aclose:
        await aclose()


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(prog="encore", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval", help="score the judge on eval/decisions.jsonl")
    p_eval.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_eval.add_argument("--build", action="store_true", help="rebuild eval/decisions.jsonl from cases/")
    p_eval.add_argument("--fit", action="store_true", help="fit pooling weights and thresholds on the tune split")
    p_eval.add_argument("--ablate", action="store_true", help="also print the ablation table")

    p_run = sub.add_parser("run", help="open the site with the companion attached")
    p_run.add_argument("--case", required=True)
    p_run.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    default_site = "/site/index.html" if (ROOT / "site/index.html").exists() else "/devsite/index.html"
    p_run.add_argument("--site", default=default_site)
    p_run.add_argument("--headless", action="store_true")
    p_run.add_argument("--root", default=str(ROOT),
                       help="directory to serve; --site is a path below it (default: the encore project)")
    p_run.add_argument("--adapter", default=None,
                       help="tag a page that has no data-encore markup, e.g. webapp_mockup (encore/web/adapters/)")

    p_serve = sub.add_parser("serve", help="local endpoint for other companions: /decide (544) and /match (desk), docs/contracts.md 7 and 10")
    p_serve.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_serve.add_argument("--port", type=int, default=8770)

    p_desk = sub.add_parser("desk", help="open the finance desk with the handover companion attached")
    p_desk.add_argument("--case", default="recon-vague-pdf")
    p_desk.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_desk.add_argument("--headless", action="store_true")

    p_cb = sub.add_parser("cedarbridge", help="open the team's Cedarbridge ERP with the handover companion attached")
    p_cb.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_cb.add_argument("--headless", action="store_true")

    p_match = sub.add_parser("match", help="score process matching and handovers on recorded desk traces")
    p_match.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_match.add_argument("--build", action="store_true", help="re-record eval/traces.jsonl by running every desk case")
    p_match.add_argument("--fit", action="store_true", help="fit pooling weights and thresholds on the tune split")
    p_match.add_argument("--split", default=None, help="record (with --build), judge and report only this split, e.g. fresh")
    p_match.add_argument("--settings", default=None, help="score with the fitted settings in this file instead of the judge's own")
    p_match.add_argument("--tag", default=None, help="suffix of the out/match_<judge>_<tag>.json detail file")

    p_scen = sub.add_parser("scenarios", help="outside test: the matcher on the teammate's synthetic scenarios")
    p_scen.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    p_scen.add_argument("--data", default=None, help="scenario folder, default ../data/synthetic_data")

    sub.add_parser("stats", help="summarise the decision log of the last run")

    args = parser.parse_args()
    if args.command == "eval":
        asyncio.run(cmd_eval(args))
    elif args.command == "run":
        from encore.companion import run_companion

        asyncio.run(run_companion(args))
    elif args.command == "desk":
        from encore.handover import run_desk

        asyncio.run(run_desk(args))
    elif args.command == "cedarbridge":
        from encore.cedarbridge import run_cedarbridge

        asyncio.run(run_cedarbridge(args))
    elif args.command == "match":
        from encore.matcheval import cmd_match

        asyncio.run(cmd_match(args))
    elif args.command == "scenarios":
        from encore.scenarios import cmd_scenarios

        cmd_scenarios(args)  # runs its own event loop
    elif args.command == "serve":
        from encore.judge import make_judge
        from encore.serve import make_server

        judge = make_judge(args.judge)
        from encore.matcheval import load_desk_fitted

        server = make_server(judge, *load_fitted(judge.name), port=args.port, desk=load_desk_fitted(judge.name))
        print(f"Encore decisions on http://127.0.0.1:{args.port}/decide with judge '{judge.name}'. Ctrl+C to stop.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    elif args.command == "stats":
        from encore.companion import print_stats

        print_stats()


if __name__ == "__main__":
    main()
