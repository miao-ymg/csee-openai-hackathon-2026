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
