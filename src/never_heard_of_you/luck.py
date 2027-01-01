"""How much of a score is luck? The school rule against lucky guesses, for questions without choices.

In an exam with four choices a wrong answer costs 1/3 point. Then blind guessing earns nothing on average: one time in four it wins a point,
three times in four it loses a third. "Where was Giulia Ferrari born?" has no choices, but the letters of the name still make some answers likely.
So here a wrong answer costs p / (1 - p), where p is the chance that this very answer is right for somebody with such a name.
With p = 1/4 that is the old 1/3.

Some names give the answer away. There a wrong answer with p = 0.99 would cost 99 points, and a right one proves nothing. So exam.py leaves out the
questions whose likeliest answer has p above 1/2. This looks only at the name and never at what a model answers, so it is fair to everybody.

Why the price is right: take one question whose answer the model does not know. Its answer is right with chance p and then earns 1, else it costs
p / (1 - p). On average that is p - (1 - p) * p / (1 - p) = 0. A question that the model does know earns 1. So the average over all questions
is the share that the model knows, whatever it says when it does not know, and however it was made to choose among its answers.

One condition is hidden in "it is right with chance p": whether the model knows a person must not depend on the place. Suppose it knows half of the people
from big places and few of the others. Then the people it does not know come from big places less often than the letters say, its guesses are right less
often than p, and the corrected score comes out too low. If it knows the people from small places better, it comes out too high. tests/test_luck.py shows both.
"""
import dataclasses
import math

import numpy as np

SURE = 1.645  # one-sided 95%


@dataclasses.dataclass
class Result:
    questions: int
    score: float   # share of right answers, as usually reported
    known: float   # share that is left after the correction for luck
    error: float   # standard error of `known`, over the questions
    times: float   # the odds of the answers that were given would have to be so many times higher, to explain the whole score as luck
    sure: float    # the same number, but with 95% certainty at least this


def correct(right, chance, question=None):
    """Take the luck out of a score.

    right[i]     was answer i right (0 or 1)
    chance[i]    how likely that answer was to be right, judged by the letters of the name alone
    question[i]  number of the question, if there are several answers to one question; they count together as one
    """
    right, chance = np.asarray(right, float), np.asarray(chance, float)
    if len(right) != len(chance) or len(right) < 2:
        raise ValueError("I need at least two answers, and one chance for each of them")
    if not (np.isin(right, (0, 1)).all() and (chance >= 0).all() and (chance < 1).all()):
        raise ValueError("right must be 0 or 1, and every chance at least 0 and below 1")
    question = np.arange(len(right)) if question is None else np.unique(question, return_inverse=True)[1]
    if question.max() < 1:
        raise ValueError("I need answers to at least two questions")
    right, cost = _average(right, question), _average(np.where(right == 1, 0, chance / (1 - chance)), question)
    n, points = len(right), right - cost
    times = right.mean() / cost.mean() if cost.any() else math.inf
    return Result(n, right.mean(), points.mean(), points.std(ddof=1) / math.sqrt(n), times, _surely(right, cost))


def _average(values, question):
    """One number per question: the average over its answers."""
    return np.bincount(question, values) / np.bincount(question)


def _surely(right, cost):
    """The largest factor g for which "all of it was luck, and the odds of every answer are g times higher than we think" is still ruled out.

    If the odds of every answer were g times higher, every wrong answer would cost exactly g times as much: g * p / (1 - p). So the corrected score
    is right.mean() - g * cost.mean(), a straight line in g, and the question is where it stops being clearly above zero (Fieller's method):
    (R - g C)^2 = z^2 (variance of right - 2 g covariance + g^2 variance of cost) / n.
    """
    if not cost.any():
        return math.inf
    r, c, n = right.mean(), cost.mean(), len(right)
    (vr, cov), (_, vc) = np.cov(right, cost) / n * SURE**2
    a, b, d = c * c - vc, r * c - cov, r * r - vr
    if d <= 0:
        return 0.0                       # not even clearly above zero without any luck
    root = b * b - a * d
    if a <= 0:                           # the cost itself is too unsure to give an upper end, the lower end still exists
        return d / (b + math.sqrt(root))
    return (b - math.sqrt(max(root, 0))) / a


def fit_to_crowd(odds, usual, truths, folds=10, doubt=4.0, spread=0.25, rounds=4, steps=30):
    """Adapt the odds to the crowd of an exam. Its people are more famous than the average, so more of them come from big cities.
    And in one crowd the names tell more than in another.

    odds[i, k]  the guesser's odds that answer k is right for question i; the last answer means "something that the guesser does not know"
    usual[k]    the same for a name without letters: how common answer k is. So odds / usual is what the letters say.
    truths[i]   the numbers of all right answers to question i, empty if the guesser does not know any of them

    The chance that answer k is right for question i becomes

        m * f[k] * usual[k] * (odds[i, k] / usual[k]) ** t,    divided by the sum of f[k] * usual[k] * (...) ** t over all answers,

    where m is how many right answers a question has on average, f[k] is a factor for each answer, and t is one number for the whole crowd: with t = 1
    the letters are as telling as the guesser thinks, with t = 0 they say nothing. Wanted are the f and the t that make the right answers most likely.
    For the f there is a simple way: at the best point, answer k is expected exactly as often as it is right, and the inner loop walks there.
    For t a few steps of Newton's method are enough. `doubt` pulls the factor of rare answers towards 1, as if each answer had been seen that many times
    just as expected; `spread` keeps t near 1 when the exam is small. The last answer is not rare, so it is not pulled.
    To keep it fair, f and t for a question come only from the questions in the other folds: no question helps to set its own odds.
    """
    right, pull = np.zeros(odds.shape, bool), np.append(np.full(odds.shape[1] - 1, doubt), 0)
    for i, truth in enumerate(truths):
        right[i, truth if len(truth) else -1] = True
    says, fitted, fold = np.log(odds / usual), np.empty_like(odds), np.arange(len(odds)) % folds
    for f in range(folds):
        x, hits = says[fold != f], right[fold != f]
        count, each, factor, t = hits.sum(0), hits.sum(1), np.ones(odds.shape[1]), 1.0
        many = count.sum() / len(x)
        for last in range(1, rounds + 1):
            weight = usual * np.exp(t * x)
            for _ in range(steps):
                expected = many * (1 / (weight @ factor) @ weight)
                factor = (count + pull) / (expected + pull)
            if last < rounds:
                share = weight * factor
                share /= share.sum(1, keepdims=True)
                mean = (share * x).sum(1)
                slope = x[hits].sum() - each @ mean - (t - 1) / spread**2
                bend = each @ ((share * x * x).sum(1) - mean**2) + 1 / spread**2
                t = min(max(t + slope / bend, 0.0), 3.0)
        new = factor * usual * np.exp(t * says[fold == f])
        fitted[fold == f] = np.minimum(many * new / new.sum(1, keepdims=True), 1)
    return fitted
