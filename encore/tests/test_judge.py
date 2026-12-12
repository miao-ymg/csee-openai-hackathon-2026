import math

from encore import evalset, wf544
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


def test_sentences_are_exact_substrings_and_only_approved_reviews_are_candidates():
    reviews = [
        {"id": "1", "status": "Approved", "text": "I was not sure.  This is the best hoodie ive ever owned."},
        {"id": "2", "status": "Pending", "text": "Absolutely love it."},
        {"id": "3", "status": "Not Approved", "text": "Worst purchase ever."},
    ]
    options = wf544.quote_candidates(reviews)
    assert [o.id for o in options] == ["review_1_s1", "review_1_s2"]
    for o in options:
        assert o.payload["quote"] in reviews[0]["text"]
    assert options[1].payload["quote"] == "This is the best hoodie ive ever owned."


async def test_eval_builds_rows_from_seed_cases_and_scores_them():
    rows = evalset.build()
    assert len(rows) >= 20
    quote_rows = [r for r in rows if r.question.id == "quote"]
    by_case = {r.id.split("/")[0]: r for r in quote_rows if "@" not in r.checkpoint}
    assert by_case["seed-544-selene-hoodie"].correct == ["review_199_s2"]
    assert by_case["seed-544-ridge-jacket"].correct == [] and not by_case["seed-544-ridge-jacket"].should_act
    assert not by_case["seed-544-luna-leggings"].should_act  # no request on the page
    decisions = await evalset.judge_rows(StubJudge(), rows)
    rep = evalset.report(rows, decisions, Thresholds())
    assert set(rep) == {"tune", "heldout"}
    assert 0.0 <= rep["tune"]["probabilities"]["all"]["top1"] <= 1.0


def _moment(task, same, fit, probs, correct=("x",), should_act=True):
    def row(qid, kind, options=()):
        return DecisionPoint(id=f"c/reviews_open/{qid}", workflow="544", checkpoint="reviews_open", state={},
                             question=Question(id=qid, kind=kind, instructions="?", options=[Option(id=o) for o in options]),
                             correct=list(correct) if qid == "quote" else [YES], should_act=should_act)

    def noul(qid, p):
        return row(qid, "noul"), Decision(question_id=qid, probabilities={YES: p, NO: 1 - p}, top=YES, p_top=p, margin=2 * p - 1)

    ranked = sorted(probs.items(), key=lambda kv: -kv[1])
    quote = Decision(question_id="quote", probabilities=probs, top=ranked[0][0], p_top=ranked[0][1],
                     margin=ranked[0][1] - ranked[1][1])
    return [noul("task", task), noul("same_product", same), noul("any_fit", fit), (row("quote", "choice", probs), quote)]


def test_policy_offers_only_when_gates_and_margin_clear():
    th = Thresholds(gate=0.7, p_top=0.5, margin=0.15)
    assert evalset.policy_outcome(_moment(0.9, 0.9, 0.9, {"x": 0.8, "y": 0.2}), th) == "offer"
    assert evalset.policy_outcome(_moment(0.9, 0.9, 0.9, {"x": 0.52, "y": 0.48}), th) == "ask"  # close call
    assert evalset.policy_outcome(_moment(0.9, 0.5, 0.9, {"x": 0.8, "y": 0.2}), th) == "ask"  # unsure it is the product
    assert evalset.policy_outcome(_moment(0.1, 0.9, 0.9, {"x": 0.8, "y": 0.2}), th) == "quiet"  # not doing the task
    assert evalset.policy_outcome(_moment(0.9, 0.9, 0.1, {"x": 0.8, "y": 0.2}), th) == "quiet"  # nothing suitable
