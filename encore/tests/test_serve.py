"""The decision endpoint on the real task 544 content."""

import json
import threading
import urllib.request
from pathlib import Path

from encore.judge import PoolConfig
from encore.policy import Thresholds
from encore.serve import decide_moment, make_server
from tests.test_companion import ScriptedJudge

CASE = json.loads((Path(__file__).resolve().parents[1] / "cases/wb-544-selene-hoodie.json").read_text())
BODY = {"request": CASE["request"], "product": CASE["product"], "reviews": CASE["reviews"],
        "recent_actions": ["Opened product Selene Yoga Hoodie", "Scrolled to the product reviews"]}
NOT_QUOTABLE = {"unit:197.1": 0.05, "unit:198.2": 0.05}  # "not my style", "the photo is a little misleading"


async def test_offer_holds_the_excerpts_the_task_requires():
    out = await decide_moment(ScriptedJudge(excerpts=NOT_QUOTABLE), PoolConfig(), Thresholds(), BODY)
    assert out["outcome"] == "offer"
    text = " ".join(q["quote"] for q in out["quotes"])
    for required in CASE["expected"]["include"]:
        assert required in text
    assert "not my style" not in text and "misleading" not in text
    assert all(any(q["quote"] in r["text"] for r in CASE["reviews"]) for q in out["quotes"])  # exact excerpts


async def test_close_call_is_asked_and_the_answer_settles_it():
    judge = ScriptedJudge(excerpts=NOT_QUOTABLE | {"unit:198.4": 0.5})
    out = await decide_moment(judge, PoolConfig(), Thresholds(), BODY | {"page": "ask"})
    assert out["outcome"] == "ask" and out["ask"]["quote"] == "Great value."
    again = await decide_moment(judge, PoolConfig(), Thresholds(), BODY | {"page": "ask", "resolved": {"unit:198.4": False}})
    assert again["outcome"] == "offer" and "Great value." not in " ".join(q["quote"] for q in again["quotes"])
    assert judge.calls == 1  # the answer did not cost a second model call


def test_http_round_trip():
    server = make_server(ScriptedJudge(excerpts=NOT_QUOTABLE), PoolConfig(), Thresholds(), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        request = urllib.request.Request(url + "/decide", data=json.dumps(BODY).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            out = json.loads(response.read())
        assert out["outcome"] == "offer" and len(out["quotes"]) == 4
        with urllib.request.urlopen(url + "/health", timeout=5) as response:
            assert json.loads(response.read())["ok"] is True
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------- /match: the desk matcher for other companions

from encore.serve import match_moment  # noqa: E402
from tests.test_handover import DeskJudge  # noqa: E402

DESK = Path(__file__).resolve().parent.parent / "desk" / "data"


def desk_context(case_id: str, attachment_open: bool = True) -> dict:
    case = json.loads((DESK / f"{case_id}.json").read_text())
    email = next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])
    mail = {"email": email, "attachment": email["attachments"][0] if attachment_open else None}
    return {"tool": "mail", "mail": mail}


async def test_match_offers_the_whole_plan_once_the_attachment_is_open():
    settings = (PoolConfig(), PoolConfig(a=1.0), Thresholds())
    body = {"context": desk_context("recon-vague-pdf"),
            "recent": ["Clicked Brightwater Life — October documents", "Clicked Open BWL-0001182.pdf"]}
    out = await match_moment(DeskJudge(), *settings, body)
    assert out["outcome"] == "offer" and out["process"] == "commission_reconciliation"
    assert out["columns"]["commission"] == "Comm amt" and out["columns"]["premium"] == "GWP"
    assert [s["state"] for s in out["plan"][:2]] == ["done", "done"] and out["actions_left"] >= 20
    assert len(out["probabilities"]) == 6 and "1,866.29" in out["reply"] and out["reply_to"] == "Brightwater Life"


async def test_match_stays_quiet_on_the_vague_email_alone_and_asks_about_an_unknown_column():
    settings = (PoolConfig(), PoolConfig(a=1.0), Thresholds())
    quiet = await match_moment(DeskJudge(), *settings, {"context": desk_context("recon-vague-pdf", attachment_open=False),
                                                        "recent": ["Clicked Brightwater Life — October documents"]})
    assert quiet["outcome"] == "quiet" and quiet["plan"] == []
    ask = await match_moment(DeskJudge(unsure_column="commission"), *settings, {"context": desk_context("recon-vague-pdf")})
    assert ask["outcome"] == "ask" and ask["ask"]["field"] == "commission" and len(ask["ask"]["options"]) == 3


def test_match_over_http():
    server = make_server(DeskJudge(), PoolConfig(), Thresholds(), port=0,
                         desk=(PoolConfig(), PoolConfig(a=1.0), Thresholds()))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/match"
        body = json.dumps({"context": desk_context("invoice-lookalike")}).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10) as response:
            out = json.loads(response.read())
        assert out["outcome"] in ("offer", "ask", "quiet") and "probabilities" in out
    finally:
        server.shutdown()
        server.server_close()
