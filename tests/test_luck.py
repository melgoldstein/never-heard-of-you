"""Worlds in which we know the truth: people whose birthplace really is drawn by the letters, and models of which we know what they know."""
import math

import numpy as np
import pytest

from never_heard_of_you.luck import correct, fit_to_crowd

PLACES, PEOPLE = 40, 900


def world(seed, factor=1.0, telling=0.15):
    """Odds from the letters, and how likely each answer really is: just so, or with odds that are `factor` times higher. Small `telling` = very telling names."""
    draw = np.random.default_rng(seed)
    odds = draw.dirichlet(np.full(PLACES, telling), PEOPLE)
    odds = 0.98 * odds + 0.02 / PLACES
    return draw, odds, factor * odds / (1 - odds + factor * odds)


def lucky(draw, odds, true, answer):
    """One answer for everybody, from a model that knows nobody. It is right by luck, with the true chance of this answer."""
    everybody = np.arange(PEOPLE)
    return (draw.random(PEOPLE) < true[everybody, answer]).astype(float), odds[everybody, answer]


def exam(draw, odds, habit, knows):
    """Everybody has a birthplace, drawn from the odds. The model tells it for the people it knows, and follows its habit for the others.
    Questions whose answer the letters give away are left out, as in exam.py."""
    truth = (draw.random((PEOPLE, 1)) > odds.cumsum(1)).sum(1).clip(max=PLACES - 1)
    answer = np.where(draw.random(PEOPLE) < knows, truth, HABITS[habit](draw, odds))
    open_ = odds.max(1) <= 0.5
    return (answer == truth)[open_].astype(float), odds[np.arange(PEOPLE), answer][open_]


HABITS = {
    "always its best guess": lambda draw, odds: odds.argmax(1),
    "always its second guess": lambda draw, odds: np.argsort(-odds, 1)[:, 1],
    "always the same place": lambda draw, odds: np.full(PEOPLE, 7),
    "any place": lambda draw, odds: draw.integers(0, PLACES, PEOPLE)}


def test_with_four_choices_it_is_the_school_rule():
    right = np.array([1, 0, 0, 1, 0, 0, 0, 1.0])
    result = correct(right, np.full(8, 0.25))
    assert result.known == pytest.approx((3 - 5 / 3) / 8)


@pytest.mark.parametrize("habit", HABITS)
@pytest.mark.parametrize("knows, telling", [(0.0, 0.15), (0.2, 0.15), (0.6, 0.15), (0.2, 0.05)])
def test_what_a_model_knows_comes_back_however_it_guesses(habit, knows, telling):
    found, scores = [], []
    for seed in range(60):
        draw, odds, _ = world(seed, telling=telling)
        result = correct(*exam(draw, odds, habit, knows))
        found.append(result.known), scores.append(result.score)
    assert np.mean(found) == pytest.approx(knows, abs=0.015)
    if habit == "always its best guess":
        assert np.mean(scores) > knows + 0.10        # the usual score is far too high here


@pytest.mark.parametrize("many_known, others_known, sign", [(0.5, 0.1, -1), (0.1, 0.5, 1), (0.3, 0.3, 0)])
def test_the_hidden_condition(many_known, others_known, sign):
    """If a model knows the people from big places better, the result is too low; if it knows the others better, too high. luck.py says why."""
    miss = []
    for seed in range(60):
        draw, odds, _ = world(seed)
        odds = odds * np.where(np.arange(PLACES) < 5, 4.0, 1.0)
        odds /= odds.sum(1, keepdims=True)
        truth = (draw.random((PEOPLE, 1)) > odds.cumsum(1)).sum(1).clip(max=PLACES - 1)
        knows, best, open_ = draw.random(PEOPLE) < np.where(truth < 5, many_known, others_known), odds.argmax(1), odds.max(1) <= 0.5
        right, chance = (knows | (best == truth))[open_], np.where(knows, 0, odds[np.arange(PEOPLE), best])[open_]
        miss.append(correct(right, chance).known - knows[open_].mean())
    assert np.mean(miss) * sign > 0.02 if sign else abs(np.mean(miss)) < 0.01


def test_the_error_is_honest():
    inside = 0
    for seed in range(400):
        draw, odds, _ = world(seed)
        result = correct(*exam(draw, odds, "always its best guess", 0.1))
        inside += abs(result.known - 0.1) <= 1.96 * result.error
    assert 0.92 <= inside / 400 <= 0.98


@pytest.mark.parametrize("factor", [1.0, 2.0])
def test_at_least_is_true_in_95_of_100_worlds(factor):
    """Here all right answers are luck, but the letters are `factor` times as telling as the guesser believes."""
    below, times = 0, []
    for seed in range(400):
        draw, odds, true = world(seed, factor)
        result = correct(*lucky(draw, odds, true, HABITS["always its second guess"](draw, odds)))
        below += result.sure <= factor
        times.append(result.times)
    assert 0.92 <= below / 400 <= 0.98
    assert np.median(times) == pytest.approx(factor, rel=0.05)


def test_five_answers_to_one_question_are_not_five_questions():
    draw, odds, _ = world(1)
    right, chance = exam(draw, odds, "always its best guess", 0.3)
    once, five = correct(right, chance), correct(np.repeat(right, 5), np.repeat(chance, 5), np.repeat(np.arange(len(right)), 5))
    assert five.questions == once.questions == len(right)
    assert five.error == pytest.approx(once.error) and five.known == pytest.approx(once.known) and five.sure == pytest.approx(once.sure)


def test_worse_than_luck_is_no_proof_of_anything():
    draw, odds, true = world(2)
    result = correct(np.eye(1, PEOPLE)[0], odds.max(1).clip(max=0.5))        # one right answer among 900, though the letters promise many
    assert result.known < 0 and result.times < 0.05 and result.sure == 0


def test_a_handful_of_questions_still_gives_a_lower_end():
    """Here the cost is so unsure that there is no upper end for the factor. The lower end must exist, and stay below the best guess."""
    result = correct([1, 1, 1, 1, 0, 0], [0.1, 0.1, 0.1, 0.1, 0.4, 0.01])
    assert 0 < result.sure < result.times < math.inf


def test_no_luck_no_correction():
    result = correct([1, 0, 1, 1], [0, 0, 0, 0])
    assert result.known == result.score == 0.75 and result.times == math.inf


@pytest.mark.parametrize("right, chance", [([1, 0], [0.5]), ([1], [0.5]), ([1, 2], [0.1, 0.1]), ([1, 0], [0.1, 1.1]), ([1, 0], [0.1, float("nan")]), ([1, 0], [0.1, 1.0])])
def test_nonsense_is_refused(right, chance):
    with pytest.raises(ValueError):
        correct(right, chance)


def test_one_question_is_no_exam():
    with pytest.raises(ValueError, match="two questions"):
        correct([1, 0, 0], [0.1, 0.2, 0.3], [7, 7, 7])


def fit(odds, truths, **settings):
    return fit_to_crowd(odds, np.full(PLACES, 1 / PLACES), truths, **settings)


def famous(seed):
    """An exam about famous people: four times as many as usual come from the first three places."""
    draw, odds, _ = world(seed)
    crowd = odds * np.where(np.arange(PLACES) < 3, 4.0, 1.0)
    crowd /= crowd.sum(1, keepdims=True)
    return odds, [[draw.choice(PLACES, p=p)] for p in crowd]


def test_the_odds_learn_that_famous_people_come_from_big_cities():
    odds, truths = famous(3)
    fitted, from_big_cities = fit(odds, truths, doubt=1), sum(t[0] < 3 for t in truths)
    assert odds[:, :3].sum() < 0.6 * from_big_cities
    assert fitted[:, :3].sum() == pytest.approx(from_big_cities, rel=0.05)
    surprise = lambda p: -np.mean([np.log2(p[i, t[0]]) for i, t in enumerate(truths)])
    assert surprise(fitted) < surprise(odds) - 0.1


def test_no_question_helps_to_set_its_own_odds():
    odds, truths = famous(3)
    changed = [[(t[0] + 1) % PLACES] if i % 10 == 0 else t for i, t in enumerate(truths)]
    before, after = fit(odds, truths), fit(odds, changed)
    assert np.allclose(before[::10], after[::10])
    assert not np.allclose(before[1::10], after[1::10])


def test_a_right_answer_that_the_guesser_does_not_know_is_not_forgotten():
    """The last answer means "somewhere else". If it were not counted, all other odds, and so the luck, would come out too high."""
    odds, truths = famous(4)
    truths = [[] if t[0] == PLACES - 1 or i % 3 == 0 else t for i, t in enumerate(truths)]
    known = sum(map(len, truths))
    assert fit(odds, truths, doubt=1)[:, :-1].sum() == pytest.approx(known, rel=0.03)


def test_two_right_answers_make_a_hit_twice_as_likely():
    odds, truths = famous(5)
    both = [[t[0], (t[0] + 5) % PLACES] for t in truths]
    assert fit(odds, both).sum(1).mean() == pytest.approx(2, abs=0.05)


@pytest.mark.parametrize("telling", [0.5, 1.0, 1.5])
def test_the_crowd_shows_how_telling_its_names_are(telling):
    """In these crowds the letters say `telling` times as much as the guesser thinks (on the scale of logarithms). The fit must find that out."""
    found, wanted, before = [], [], []
    for seed in range(5):
        draw, odds, _ = world(seed)
        crowd = odds**telling / (odds**telling).sum(1, keepdims=True)
        best = np.arange(PEOPLE), odds.argmax(1)
        found.append(fit(odds, [[draw.choice(PLACES, p=p)] for p in crowd])[best].mean())
        wanted.append(crowd[best].mean()), before.append(odds[best].mean())
    assert np.mean(found) == pytest.approx(np.mean(wanted), abs=0.015)
    if telling != 1:
        assert abs(np.mean(before) - np.mean(wanted)) > 0.12     # without the fit it would be far off


def test_a_small_exam_changes_little():
    """Ten questions, and by accident every best guess is right. That must not turn every name into a proof."""
    _, odds, _ = world(8)
    odds, best = odds[:10], odds[:10].argmax(1)
    careful, bold = (fit(odds, [[b] for b in best], doubt=1e3, spread=s)[np.arange(10), best].mean() for s in (0.25, 100))
    assert careful < odds.max(1).mean() + 0.15 and bold > careful + 0.1
