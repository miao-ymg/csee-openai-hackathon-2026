"""The process matcher on ten scenarios a teammate wrote on her own (data/synthetic_data).

An outside test: every setting comes from our own recorded desk traces (`matcheval.load_desk_fitted`)
and nothing here is fitted or adjusted on the scenarios. Each scenario is an email, usually with a
PDF, and the process she expects (or none). We turn it into the page context our desk produces,
judge it once, and score the verdict.

    uv run python -m encore.scenarios --judge stub
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import re
import statistics
import zlib
from pathlib import Path
from typing import Any

from encore import matcher, tracing
from encore import sop as sops

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "data/synthetic_data"
HER_CORPUS = Path("sop-matcher/agent/sop_corpus")  # next to the scenario folder
OUT = ROOT / "out"

SAME = {"insurance_commission_reconciliation": "commission_reconciliation"}  # her id -> ours
# Keywords for the offline baseline, for her two processes we do not have. They are the nouns of
# her own trigger sentence, written down before any scenario was judged and not tuned afterwards.
CUES = {
    "vendor_invoice_processing": ["invoice", "vendor", "supplier", "purchase order", "line items", "quantities",
                                  "unit price", "total due"],
    "customer_refund_request": ["refund", "customer", "order number", "receipt", "broken", "defective", "unwanted"],
}


# ------------------------------------------------------------------- PDF text

_TOKEN = re.compile(r"""
    \((?:\\.|[^\\()]|\((?:\\.|[^\\()])*\))*\)   # (text), with one level of brackets inside
  | <[0-9A-Fa-f\s]*>                            # <hex text>
  | [\[\]]
  | /[^\s/\[\]()<>]*
  | [-+]?(?:\d+\.?\d*|\.\d+)
  | [A-Za-z'"*]+
""", re.X | re.S)
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f"}
_IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mul(m: tuple[float, ...], n: tuple[float, ...]) -> tuple[float, ...]:
    """m followed by n, both as PDF matrices (a b c d e f)."""
    return (m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3],
            m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5])


def _string(token: str) -> str:
    """The text of a (literal) or <hex> string. The standard fonts here use Windows Latin."""
    if token.startswith("<"):
        digits = re.sub(r"\s", "", token[1:-1])
        return bytes.fromhex(digits + "0" * (len(digits) % 2)).decode("cp1252", "replace")

    def unescape(m: re.Match[str]) -> str:
        code = m.group(1)
        if code[0] in "01234567":
            return chr(int(code, 8) & 0xFF)
        return "" if code == "\n" else _ESCAPES.get(code, code)

    plain = re.sub(r"\\([0-7]{1,3}|.)", unescape, token[1:-1], flags=re.S)
    return plain.encode("latin-1", "replace").decode("cp1252", "replace")


def _decode(data: bytes, filters: list[str]) -> bytes:
    for name in filters:
        if name == "ASCII85Decode":
            data = base64.a85decode(data.strip(), adobe=data.strip().endswith(b"~>"))  # ReportLab ends with ~>, no <~
        elif name == "ASCIIHexDecode":
            data = bytes.fromhex(re.sub(rb"[\s>]", b"", data).decode())
        elif name == "FlateDecode":
            data = zlib.decompress(data)
        else:
            raise ValueError(f"stream filter {name} is not supported")
    return data


def _page_streams(pdf: bytes) -> list[str]:
    """The decoded content stream of every page, in page order."""
    objects: dict[int, tuple[bytes, bytes | None]] = {}
    for m in re.finditer(rb"(\d+)\s+\d+\s+obj\b(.*?)\bendobj", pdf, re.S):
        head, _, rest = m.group(2).partition(b"stream")
        body = rest.rpartition(b"endstream")[0] if rest else None
        objects[int(m.group(1))] = (head, body.lstrip(b"\r\n") if body is not None else None)

    def refs(head: bytes, key: bytes) -> list[int]:
        found = re.search(key + rb"\s*(\[[^\]]*\]|\d+\s+\d+\s+R)", head)
        return [int(n) for n in re.findall(rb"(\d+)\s+\d+\s+R", found.group(1))] if found else []

    def pages(number: int, seen: set[int]) -> list[int]:
        head = objects.get(number, (b"", None))[0]
        if number in seen or not head:
            return []
        seen.add(number)
        if re.search(rb"/Type\s*/Pages\b", head):
            return [p for kid in refs(head, rb"/Kids") for p in pages(kid, seen)]
        return [number]

    roots = [n for n, (head, _) in objects.items() if re.search(rb"/Type\s*/Pages\b", head) and b"/Parent" not in head]
    out = []
    for page in (p for root in roots for p in pages(root, set())):
        parts = []
        for number in refs(objects[page][0], rb"/Contents"):
            head, body = objects.get(number, (b"", None))
            if body is not None:
                names = re.search(rb"/Filter\s*(\[[^\]]*\]|/\w+)", head)
                filters = re.findall(r"/(\w+)", names.group(1).decode()) if names else []
                parts.append(_decode(body, filters).decode("latin-1"))
        out.append("\n".join(parts))
    return out


def _text_runs(stream: str) -> list[tuple[float, float, float, str]]:
    """Every piece of shown text as (x, y, font size, text) in page coordinates, turned upright."""
    ctm, saved = _IDENTITY, []
    line_start = text = _IDENTITY  # the text line matrix and the text matrix
    size = leading = 0.0
    moved = True  # a text shown without moving first continues the previous piece
    runs: list[list[Any]] = []
    stack: list[Any] = []
    array: list[Any] | None = None

    def new_line(dx: float, dy: float) -> None:
        nonlocal line_start, text, moved
        line_start = text = _mul((1.0, 0.0, 0.0, 1.0, dx, dy), line_start)
        moved = True

    def show(piece: str) -> None:
        nonlocal moved
        if not piece:
            return
        if not moved and runs:
            runs[-1][4] += piece
            return
        m = _mul(text, ctm)
        scale = math.hypot(m[0], m[1])
        runs.append([m[4], m[5], (size or 10.0) * scale, math.atan2(m[1], m[0]), piece])
        moved = False

    for token in _TOKEN.findall(stream):
        first = token[0]
        if first == "[":
            array = []
        elif first == "]":
            stack.append(array or [])
            array = None
        elif first in "(<" or first == "/" or first in "+-.0123456789":
            value: Any = _string(token) if first in "(<" else token if first == "/" else float(token)
            (stack if array is None else array).append(value)
        else:
            numbers = [v for v in stack if isinstance(v, float)]
            if token == "q":
                saved.append(ctm)
            elif token == "Q":
                ctm, moved = (saved.pop() if saved else ctm), True
            elif token == "cm" and len(numbers) >= 6:
                ctm, moved = _mul(tuple(numbers[-6:]), ctm), True
            elif token == "BT":
                line_start = text = _IDENTITY
                moved = True
            elif token == "Tf" and numbers:
                size = numbers[-1]
            elif token == "TL" and numbers:
                leading = numbers[-1]
            elif token == "Tm" and len(numbers) >= 6:
                line_start = text = tuple(numbers[-6:])
                moved = True
            elif token in ("Td", "TD") and len(numbers) >= 2:
                if token == "TD":
                    leading = -numbers[-1]
                new_line(numbers[-2], numbers[-1])
            elif token == "T*":
                new_line(0.0, -leading)
            elif token in ("Tj", "'", '"', "TJ"):
                if token in ("'", '"'):
                    new_line(0.0, -leading)
                last = stack[-1] if stack else ""
                # In a TJ list a large negative number between two strings is a gap between words.
                parts = last if isinstance(last, list) else [last]
                show("".join(p if isinstance(p, str) else (" " if p < -200 else "") for p in parts))
            stack.clear()

    if not runs:
        return []
    # A slightly rotated page (a "scanned" look) would put one row on several heights: undo the turn.
    angle = statistics.median(r[3] for r in runs)
    cos, sin = math.cos(angle), math.sin(angle)
    return [(x * cos + y * sin, -x * sin + y * cos, s, piece) for x, y, s, _, piece in runs]


def _lines(runs: list[tuple[float, float, float, str]]) -> list[list[str]]:
    """Text pieces grouped into lines top to bottom, each line's cells left to right."""
    lines: list[list[tuple[float, float, float, str]]] = []
    for run in sorted(runs, key=lambda r: (-r[1], r[0])):
        last = lines[-1][-1] if lines else None
        # Same line while the baseline moves by less than 0.4 of the smaller font size: enough for
        # cells set by hand at slightly different heights, well under the distance to the next line.
        if last and last[1] - run[1] <= 0.4 * min(last[2], run[2]):
            lines[-1].append(run)
        else:
            lines.append([run])
    cells = [[" ".join(r[3].split()) for r in sorted(line, key=lambda r: r[0])] for line in lines]
    return [[c for c in line if c] for line in cells if any(line)]


def _table(lines: list[list[str]]) -> tuple[int, int]:
    """Where the table is: (index of its header line, index after its last row), or (0, 0).

    A table is the largest block of at least three lines in a row that all have the same number of
    cells, three or more. Lines of two cells are left alone: they are mostly a label and its value.
    """
    best, best_cells, start = (0, 0), 0, 0
    for i in range(1, len(lines) + 1):
        if i == len(lines) or len(lines[i]) != len(lines[start]):
            width, height = len(lines[start]), i - start
            if width >= 3 and height >= 3 and width * height > best_cells:
                best, best_cells = (start, i), width * height
            start = i
    return best


def read_pdf(path: Path | bytes) -> dict[str, Any]:
    """The text of a PDF with the standard library only: lines, and the table if one is recognisable.

    `path` may also be the file's bytes, for a PDF fetched from a page.

    Returns `lines` (top to bottom), `title_lines` (the lines above the table, or all lines when
    there is no table), `columns`, `rows`, `total_line`, and `error` (set when nothing could be read).
    """
    out: dict[str, Any] = {"lines": [], "title_lines": [], "columns": [], "rows": [], "total_line": "", "error": None}
    try:
        data = path if isinstance(path, bytes) else Path(path).read_bytes()
        lines = [line for stream in _page_streams(data) for line in _lines(_text_runs(stream))]
    except Exception as error:  # a broken or unusual file must not stop the other scenarios
        return out | {"error": f"{type(error).__name__}: {error}"}
    if not lines:
        return out | {"error": "no text found in the PDF"}
    joined = ["  ".join(line) for line in lines]
    head, end = _table(lines)
    if not end:
        return out | {"lines": joined, "title_lines": joined}
    block, title = lines[head:end], joined[:head]
    total = next((text for text in joined[end:] if re.search(r"\btotal\b", text, re.I)), "")
    firsts = [line[0] for line in block]
    if all(f.isdigit() for f in firsts) and all(int(b) - int(a) == 1 for a, b in zip(firsts, firsts[1:])):
        # A spreadsheet printed with its frame: row numbers down the left edge and a line of column
        # letters on top. Neither is data.
        block, total = [line[1:] for line in block], re.sub(r"^\d+\s+", "", total)
        if head and all(re.fullmatch(r"[A-Z]{1,2}", cell) for cell in lines[head - 1]):
            title = title[:-1]
    return out | {"lines": joined, "title_lines": title, "columns": block[0], "rows": block[1:], "total_line": total}


# ------------------------------------------------------- scenarios and options


def recent_actions(email: dict[str, Any], filename: str | None) -> list[str]:
    """The clerk opened the email and then its attachment, worded as the live loop records clicks."""
    name = f"{email.get('from')} — {email.get('subject')}".strip()[:70]  # the loop keeps 70 characters of a name
    return [f"Clicked {name}"] + ([f"Clicked Open {filename}"] if filename else [])


def load_scenarios(data_dir: Path | None = None) -> list[dict[str, Any]]:
    """Every scenario of the manifest with the page context our desk would give and the judge's state."""
    data_dir = Path(data_dir or DATA)
    out = []
    for entry in json.loads((data_dir / "manifest.json").read_text()):
        folder = data_dir / Path(entry["scenario_id"]).name
        raw = json.loads((folder / "email.json").read_text())
        pdf = folder / "attachment.pdf"
        read = read_pdf(pdf) if pdf.exists() else None
        email = {"id": folder.name, "from": raw.get("from"), "from_email": raw.get("from"),
                 "subject": raw.get("subject"), "received": raw.get("date"), "body": raw.get("body") or "",
                 "attachments": [pdf.name] if read else [], "answered": False}
        attachment = None
        if read and not read["error"]:  # a PDF we cannot read stays closed: the email is judged alone
            attachment = {"filename": pdf.name, "kind": "pdf",
                          **{k: read[k] for k in ("title_lines", "columns", "rows", "total_line")}}
        context = {"tool": "mail", "mail": {"view": "message", "email": email, "attachment": attachment}}
        out.append({"id": folder.name, "expected": SAME.get(entry["expected_sop"], entry["expected_sop"]),
                    "tier": entry.get("expected_confidence_tier", ""), "notes": entry.get("notes", ""),
                    "context": context, "pdf_error": read["error"] if read else None,
                    "state": matcher.build_state(context, recent_actions(email, attachment and pdf.name))})
    return out


def options(her_corpus: Path | None = None) -> tuple[sops.Sop, ...]:
    """What the process question chooses from: our six processes plus her two that we do not have.

    Hers are built in memory from her files; nothing is added to our corpus folder.
    """
    ours = sops.corpus("finance")
    # She gives no run counts. Her processes get the median of our six (10), so the prior neither
    # favours nor buries them.
    runs = int(statistics.median(s.runs for s in ours))
    known = {s.id for s in ours} | set(SAME)
    extra = []
    if not (her_corpus and Path(her_corpus).is_dir()):
        her_corpus = DATA.parent / HER_CORPUS
    for path in sorted(Path(her_corpus).glob("*.json")):
        raw = json.loads(path.read_text())
        if raw["id"] not in known:
            when = " ".join([raw["trigger"], "Not this when:", *raw.get("not_this_when", [])])
            extra.append(sops.Sop(id=raw["id"], title=raw["title"], when=when, cues=CUES.get(raw["id"], []), runs=runs))
    return ours + tuple(extra)


# --------------------------------------------------------------------- judging


async def run(judge_name: str | None, data_dir: Path | None = None) -> dict[str, Any]:
    """Judge every scenario once and score the verdict. Writes nothing."""
    from encore.judge import decide, make_judge
    from encore.matcheval import load_desk_fitted

    data_dir = Path(data_dir or DATA)
    judge = make_judge(judge_name)
    cfg, _, thresholds = load_desk_fitted(judge.name)  # fitted on our own desk traces, never on the scenarios
    questions = matcher.match_questions(options(data_dir.parent / HER_CORPUS))
    rows = []
    for sc in load_scenarios(data_dir):
        expected = sc["expected"]
        with tracing.moment("scenario", session="scenarios", input=sc["state"], tags=[judge.name, "scenarios"],
                            metadata={"scenario": sc["id"], "expected": expected, "tier": sc["tier"],
                                      "notes": sc["notes"], "pdf_error": sc["pdf_error"]}) as trace:
            decisions = await decide(judge, sc["state"], questions, cfg)
            match = matcher.match_verdict(decisions, thresholds)
            process = decisions[matcher.PROCESS]
            offered = match.sop_id if match.outcome == "offer" else None
            # Right: the expected process is offered, or nothing is offered when none is expected.
            right = offered == expected if expected != "none" else offered is None
            row = {"id": sc["id"], "expected": expected, "tier": sc["tier"], "top": process.top,
                   "p_top": round(process.p_top, 4),
                   "p_expected": round(process.probabilities.get(expected, 0.0), 4) if expected != "none" else None,
                   "p_working": round(match.p_working, 4), "outcome": match.outcome, "reason": match.reason,
                   "offered": offered, "right": right,
                   "error": None if right else "wrong_offer" if offered else "missed", "pdf_error": sc["pdf_error"]}
            trace.done(output={k: row[k] for k in ("top", "p_top", "outcome", "reason", "offered")}
                       | {"probabilities": {k: d.probabilities for k, d in decisions.items()}},
                       scores={"correct": right, "expected": expected, "p_working": row["p_working"]})
        rows.append(row)
    aclose = getattr(judge, "aclose", None)
    if aclose:
        await aclose()
    tracing.flush()
    return {"judge": judge.name, "rows": rows, "right": sum(r["right"] for r in rows), "total": len(rows),
            "wrong_offers": sum(r["error"] == "wrong_offer" for r in rows),
            "missed": sum(r["error"] == "missed" for r in rows)}


def format_table(result: dict[str, Any]) -> str:
    def number(p: float | None) -> str:
        return "-" if p is None else f"{p:.2f}"

    head = ["scenario", "expected", "tier", "top process", "p(top)", "p(exp)", "working", "verdict", "reason", "right"]
    body = [[r["id"], r["expected"], r["tier"], r["top"], number(r["p_top"]), number(r["p_expected"]),
             number(r["p_working"]), r["outcome"], r["reason"], "yes" if r["right"] else "NO"] for r in result["rows"]]
    widths = [max(len(line[i]) for line in [head] + body) for i in range(len(head))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip() for line in [head] + body]
    for r in result["rows"]:
        if r["pdf_error"]:
            lines.append(f"{r['id']}: the PDF could not be read ({r['pdf_error']}); judged on the email alone")
    return "\n".join(lines)


def cmd_scenarios(args: Any) -> None:
    """`--judge NAME [--data FOLDER]`: print the table and write out/scenarios_<judge>.json."""
    from encore.matcheval import load_desk_fitted

    data = getattr(args, "data", None)
    result = asyncio.run(run(args.judge, Path(data) if data else None))
    cfg, _, thresholds = load_desk_fitted(result["judge"])
    with_process = [r for r in result["rows"] if r["expected"] != "none"]
    print(format_table(result))
    print(f"\njudge '{result['judge']}': {result['right']} of {result['total']} right, {result['wrong_offers']} wrong "
          f"offers, {result['missed']} missed; expected process on top in "
          f"{sum(r['top'] == r['expected'] for r in with_process)} of {len(with_process)} "
          f"(gate {thresholds.gate}, include {thresholds.include}, fitted on our desk traces only)")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"scenarios_{result['judge']}.json"
    path.write_text(json.dumps(result | {"pool": cfg.model_dump(), "thresholds": thresholds.model_dump()}, indent=2) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


def print_pdf_text(data_dir: Path | None = None) -> None:
    """What the reader gets out of every PDF, to check it by eye against the manifest notes."""
    for folder in sorted(Path(data_dir or DATA).glob("scenario_*")):
        if (folder / "attachment.pdf").exists():
            got = read_pdf(folder / "attachment.pdf")
            print(f"===== {folder.name} {got['error'] or ''}", *got["lines"], sep="\n")
            print(f"-- title lines: {got['title_lines']}\n-- columns: {got['columns']}\n"
                  f"-- rows: {len(got['rows'])}, first {got['rows'][:1]}\n-- total line: {got['total_line']!r}")


if __name__ == "__main__":
    from encore.cli import load_env

    parser = argparse.ArgumentParser(description="Run the process matcher on the teammate's ten scenarios.")
    parser.add_argument("--judge", choices=["jev", "openai", "stub"], default=None)
    parser.add_argument("--data", default=None, help="scenario folder (default: data/synthetic_data in the repository)")
    parser.add_argument("--text", action="store_true", help="only print the text read from every PDF")
    arguments = parser.parse_args()
    if arguments.text:
        print_pdf_text(Path(arguments.data) if arguments.data else None)
    else:
        load_env()
        cmd_scenarios(arguments)
