import math

from encore import evalset, policy, wf544
from encore.evalset import Thresholds
from encore.judge import PoolConfig, StubJudge, decide, pool, prior_from_counts
from encore.schema import NO, YES, Decision, DecisionPoint, Option, Question


def choice(*ids, priors=None):
    priors = priors or [None] * len(ids)
    return Question(id="q", kind="choice", instructions="?", options=[Option(id=i, prior=p) for i, p in zip(ids, priors)])


class FirstOptionBias:
    """A judge that always puts 0.7 on whichever option is listed first."""

    name = "biased"

    async def ask(self, state, questions):
        out = {}
        for q in questions:
            ids = q.option_ids()
            out[q.id] = {i: (0.7 if n == 0 else 0.3 / (len(ids) - 1)) for n, i in enumerate(ids)}
        return out


async def test_order_averaging_cancels_first_option_bias():
    q = choice("a", "b")
    biased = await decide(FirstOptionBias(), {}, [q], PoolConfig(order_average=False))
    averaged = await decide(FirstOptionBias(), {}, [q], PoolConfig(order_average=True))
    assert biased["q"].top == "a" and math.isclose(biased["q"].p_top, 0.7)
    assert math.isclose(averaged["q"].probabilities["a"], 0.5) and math.isclose(averaged["q"].margin, 0.0, abs_tol=1e-9)


def test_prior_from_counts_is_smoothed_and_uniform_without_counts():
    assert prior_from_counts(choice("a", "b")) == {"a": 0.5, "b": 0.5}
    prior = prior_from_counts(choice("a", "b", priors=[4, 0]))
    assert math.isclose(prior["a"], 5 / 6) and math.isclose(prior["b"], 1 / 6)


def test_pooling_moves_a_tie_toward_the_prior_and_weight_zero_ignores_it():
    judged = {"a": 0.5, "b": 0.5}
    prior = {"a": 0.8, "b": 0.2}
    assert pool(judged, prior, a=0.0, b=1.0) == judged
    pooled = pool(judged, prior, a=1.0, b=1.0)
    assert math.isclose(pooled["a"], 0.8) and math.isclose(sum(pooled.values()), 1.0)


def test_calibration_is_applied_to_excerpts_only_and_identity_by_default():
    from encore.judge import calibrate, finalise

    unit = Question(id="unit:1.1", kind="noul", instructions="?")
    gate = Question(id="task", kind="noul", instructions="?")
    raw = {YES: 0.6, NO: 0.4}
    assert math.isclose(finalise(unit, raw, {}, PoolConfig())[YES], 0.6)
    sharper = finalise(unit, raw, {}, PoolConfig(cal_scale=3.0))
    assert sharper[YES] > 0.75 and math.isclose(sum(sharper.values()), 1.0)
    assert finalise(gate, raw, {}, PoolConfig(cal_scale=3.0)) == raw
    assert calibrate(0.5, 2.0, -1.0) < 0.5  # a negative shift lowers every probability


def test_excerpts_are_exact_and_only_from_approved_reviews():
    reviews = [
        {"id": "1", "status": "Approved", "text": "Not my style but I was super cold and it did the job.  Great value."},
        {"id": "2", "status": "Pending", "text": "Absolutely love it."},
        {"id": "3", "status": "Not Approved", "text": "Worst purchase ever."},
        {"id": "4", "status": "Approved", "text": "Thicker than you realize, which is a good thing! So light and comfortable, I bought a second pair."},
    ]
    units = wf544.quote_units(reviews)
    assert [u["quote"] for u in units] == [
        "Not my style", "I was super cold and it did the job.", "Great value.",  # cut at the contrast
        "Thicker than you realize, which is a good thing!",  # a comma that continues the statement is not a cut
        "So light and comfortable", "I bought a second pair.",
    ]
    texts = {r["id"]: r["text"] for r in reviews}
    assert all(texts[u["review_id"]][u["start"]:u["end"]] == u["quote"] for u in units)
    # Neighbours are joined back into the original wording; others stay separate.
    merged = wf544.merge_units(units, ["unit:1.2", "unit:1.3", "unit:4.2", "unit:4.3"], reviews)
    assert [m["quote"] for m in merged] == ["I was super cold and it did the job.  Great value.",
                                            "So light and comfortable, I bought a second pair."]


async def test_eval_builds_rows_from_cases_and_scores_them():
    rows = evalset.build()
    assert len(rows) >= 40
    label = {r.id: r for r in rows}
    assert label["wb-544-selene-hoodie/reviews_open/unit:199.2"].correct == [YES]
    assert label["wb-544-selene-hoodie/reviews_open/unit:198.2"].correct == [NO]
    assert label["wb-544-selene-hoodie/reviews_open/unit:198.4"].optional
    assert not label["seed-544-ridge-jacket/reviews_open/unit:402.1"].should_act  # nothing there is worth quoting
    assert not label["seed-544-luna-leggings/reviews_open/unit:501.1"].should_act  # no request
    decisions = await evalset.judge_rows(StubJudge(), rows)
    rep = evalset.report(rows, decisions, Thresholds())
    assert set(rep) == {"tune", "heldout"}
    assert 0.0 <= rep["tune"]["probabilities"]["excerpt"]["top1"] <= 1.0


def _moment(task, same, excerpts, should_act=True):
    """One moment: two gates and labelled excerpts given as {name: (probability, label)}."""
    def pair(qid, p, correct):
        row = DecisionPoint(id=f"c/reviews_open/{qid}", workflow="544", checkpoint="reviews_open", state={},
                            question=Question(id=qid, kind="noul", instructions="?"), correct=correct, should_act=should_act)
        return row, Decision(question_id=qid, probabilities={YES: p, NO: 1 - p}, top=YES if p >= 0.5 else NO,
                             p_top=max(p, 1 - p), margin=abs(2 * p - 1))

    return [pair("task", task, [YES]), pair("same_product", same, [YES])] + [
        pair(f"unit:{name}", p, [label]) for name, (p, label) in excerpts.items()]


def test_policy_offers_asks_or_stays_quiet():
    th = Thresholds(gate=0.7, include=0.7, exclude=0.3)
    clear = {"a": (0.9, YES), "b": (0.1, NO)}
    assert evalset.policy_outcome(_moment(0.9, 0.9, clear), th) == "offer"
    assert evalset.policy_outcome(_moment(0.9, 0.9, clear | {"c": (0.5, YES)}), th) == "ask"  # one close call
    assert evalset.policy_outcome(_moment(0.9, 0.5, clear), th) == "ask"  # unsure it is the product
    assert evalset.policy_outcome(_moment(0.5, 0.9, clear), th) == "quiet"  # unsure it is the task: wait
    assert evalset.policy_outcome(_moment(0.1, 0.9, clear), th) == "quiet"  # not doing the task
    assert evalset.policy_outcome(_moment(0.9, 0.9, {"a": (0.2, NO), "b": (0.1, NO)}), th) == "quiet"  # nothing fits
    many = {name: (0.5, YES) for name in "cde"}
    assert evalset.policy_outcome(_moment(0.9, 0.9, clear | many), th) == "quiet"  # three close calls: too unsure to step in


def test_an_offer_is_right_only_if_the_whole_set_is_right():
    th = Thresholds(gate=0.7, include=0.7, exclude=0.3)

    def score(excerpts):
        members = _moment(0.9, 0.9, excerpts)
        return evalset.policy_metrics([r for r, _ in members], {r.id: d for r, d in members}, th)

    assert score({"a": (0.9, YES), "b": (0.1, NO)})["offers_right"] == 1
    assert score({"a": (0.9, YES), "b": (0.9, NO)})["offers_wrong"] == 1  # quoted a complaint
    assert score({"a": (0.9, YES), "b": (0.1, YES)})["offers_wrong"] == 1  # left out one that belongs
    answered = policy.verdict({r.question.id: d for r, d in _moment(0.9, 0.9, {"a": (0.9, YES), "c": (0.5, YES)})}, th,
                              resolved={"unit:c": True})
    assert answered.outcome == "offer" and answered.include == ["unit:a", "unit:c"]  # the person's answer settles it
