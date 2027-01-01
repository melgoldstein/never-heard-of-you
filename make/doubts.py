"""How sure is the main number? Doubts that helpers raised when they looked for faults in the finished project, each measured.
Written after the final tests, so this is no test that was planned.

    python make/doubts.py WORK_FOLDER

1. Other questions: what if HELM had drawn 900 other people?
2. Uneven knowledge: luck.py says that knowing a person must not depend on the place. Do the published models keep to that, and what does it change if not?
3. Both ends: are unlikely answers right more often than the guesser says, and likely ones less often? All three exams together.
4. A very uneven crowd: does the fit still take all the luck away, when far more people than usual come from the biggest places?
5. Or do the models only read names better than the guesser? A player who knows nobody, judged by a guesser that is worse than the player, leaves the same traces as 2.

Writes results/doubts.json.
"""
import gzip
import json
import pathlib
import sys

import numpy as np

from count import HOME, Birth, by_level, mean_of, players
from never_heard_of_you.luck import correct, fit_to_crowd

EDGES, WORLDS, DRAWS, SLOW = (20, 100, 500), 200, 10_000, 1000            # the groups of places: the 20 most common ones, up to 100, up to 500, all others in the list, not in the list
BEST = "best guess of our guesser"


def group_of(places):
    """The guesser's places stand in the order of how common they are, the most common first."""
    return np.searchsorted(EDGES, places, side="right")


class Uneven:
    """Take the luck out when a model may know people from some groups of places better than others.

    Let k[g] be the share of people from group g that the model knows. Whoever it does not know comes from place a not with chance p[a], but with
    q[a] = p[a] * (1 - k[g(a)]) / (sum over all places b of p[b] * (1 - k[g(b)])). So a wrong answer a costs q / (1 - q), and it is paid by the group of a.
    The k that fits its own prices is found by repeating this.
    """

    def __init__(self, exam):
        self.exam, self.many = exam, len(EDGES) + 2
        group = np.append(group_of(np.arange(exam.odds.shape[1] - 1)), self.many - 1)
        self.mass = np.stack([exam.odds[:, group == g].sum(1) for g in range(self.many)], 1)
        self.mass /= self.mass.sum(1, keepdims=True)
        self.home = np.array([group[min(truth)] if len(truth) else self.many - 1 for truth in exam.truths])

    def said(self, answers):
        """The group of the place that each answer means, in the order of Exam.mark."""
        means = [(i, self.exam.meaning(*texts)) for i, *texts in answers if self.exam.open[i]]
        return np.array([group_of(max(places, key=lambda k: self.exam.odds[i, k])) if places else self.many - 1 for i, places in means])

    def known(self, right, chance, question, said, times=None, rounds=60):
        """The share that is left, and the share for each group of places. times[i]: how often question i counts (once, if nothing is said)."""
        times = np.ones(len(self.home)) if times is None else times
        part = (times / np.maximum(np.bincount(question, minlength=len(times)), 1))[question]      # all answers to one question count together as one
        asked = np.unique(question)
        home, people = self.home[question], np.bincount(self.home[asked], times[asked], self.many)
        k, won = np.zeros(self.many), np.bincount(home, part * right, self.many)
        for _ in range(rounds):
            q = np.minimum(chance * (1 - k[said]) / (self.mass @ (1 - k))[question], 0.5)
            paid = np.bincount(said, part * np.where(right == 1, 0, q / (1 - q)), self.many)
            k = np.clip((won - paid) / np.maximum(people, 1), 0, 0.99)
        return (won - paid).sum() / people.sum(), k


def planted(exam, often, rest):
    """A player knows one share of the people from the 100 most common places and another share of all others. What does each way find?"""
    uneven, answers, draw, found = Uneven(exam), players(exam)[BEST], np.random.default_rng(3), []
    (right, chance, question), said = exam.mark(answers), uneven.said(answers)
    share = np.where(uneven.home[question] < 2, often, rest)
    for _ in range(WORLDS):
        knows = draw.random(len(right)) < share
        now = np.where(knows, 1, right)
        found.append((knows.mean(), correct(now, chance, question).known, uneven.known(now, chance, question, said)[0]))
    return dict(zip(("knows", "the letters find", "the uneven way finds"), np.mean(found, 0).tolist()))


def better_reader(exam):
    """The best guess of the guesser knows nobody. Here it is judged by a guesser that does not see the letters, so all that the letters tell looks like knowledge."""
    answers, blind = players(exam)[BEST], exam.without_letters()
    (right, chance, question), uneven = blind.mark(answers), Uneven(blind)
    known, k = uneven.known(right, chance, question, uneven.said(answers))
    return {"the letters find": correct(right, chance, question).known, "the uneven way finds": known,
            "right if the place is not in the list": right[uneven.home[question] == uneven.many - 1].mean(), "known by group": k.tolist()}


def crowded(exam, more, worlds=10):
    """Exams with the same names, but the right places are drawn: from the odds of the guesser, with those of the 50 most common places `more` times higher.
    A player who knows nobody gives the best guess of the fitted guesser. What is right, and what is left?"""
    draw, usual, found = np.random.default_rng(6), exam.guesser.odds(""), []
    plain = np.stack([exam.guesser.odds(name) for name in exam.names])
    truth = plain * np.where(np.arange(len(usual)) < 50, more, 1)
    edge = (truth / truth.sum(1, keepdims=True)).cumsum(1)
    for _ in range(worlds):
        home = np.minimum((edge < draw.random((len(edge), 1))).sum(1), len(usual) - 1)
        odds = fit_to_crowd(plain, usual, [[k] if k < len(usual) - 1 else [] for k in home])[:, :-1]
        best, chance = odds.argmax(1), odds.max(1)
        result = correct((best == home)[chance <= 0.5], chance[chance <= 0.5])
        found.append((result.score, result.known))
    return dict(zip(("right", "left"), np.mean(found, 0).tolist()))


def both_ends(exams):
    """The best guesses on all exams, apart by chance."""
    marked = [exam.mark(players(exam)[BEST])[:2] for exam in exams.values()]
    return {"all": by_level(*map(np.concatenate, zip(*marked))), **{name: by_level(*one) for name, one in zip(exams, marked)}}


def main(work):
    exam = Birth(work, "place_of_birth")
    exams = {"helm": exam, **{f"crowd-{year}": Birth(work, f"crowd-{year}") for year in (2026, 2027)}}
    ends, uneven, table, points, drawn, draw = both_ends(exams), Uneven(exam), {}, [], [], np.random.default_rng(4)
    chosen = [np.bincount(draw.integers(0, len(exam.names), len(exam.names)), minlength=len(exam.names)).astype(float) for _ in range(DRAWS)]
    for file in sorted((work / "exam" / "answers" / "place_of_birth").glob("*.json.gz")):
        answers = [(exam.number[i], text) for i, _, texts in json.loads(gzip.decompress(file.read_bytes()))["rows"] for text, _ in texts]
        right, chance, question = exam.mark(answers)
        said = uneven.said(answers)
        known, k = uneven.known(right, chance, question, said)
        level = np.array([r["right"] / r["expected"] for r in ends["all"]])[np.searchsorted([r["from"] for r in ends["all"]], chance, side="right") - 1]
        table[file.name.removesuffix(".json.gz")] = {
            "score": correct(right, chance, question).score, "known": correct(right, chance, question).known, "known if uneven": known,
            "known if both ends are repaired": correct(right, np.minimum(chance * level, 0.5), question).known,
            "known if both": uneven.known(right, np.minimum(chance * level, 0.5), question, said)[0],
            "right if the place is not in the list": right[uneven.home[question] == uneven.many - 1].mean(), "known by group": k.tolist()}
        drawn.append([uneven.known(right, chance, question, said, times, 10)[0] for times in chosen[:SLOW]])
        points.append([mean_of(x, question, len(exam.names)) for x in (right, np.where(right == 1, 1, -chance / (1 - chance)))])
    points = np.array(points)
    share = lambda key: float(np.median([1 - r[key] / r["score"] for r in table.values()]))
    means = [np.nansum(points * times, 2) / (~np.isnan(points) * times).sum(2) for times in chosen]
    middle = lambda known: np.percentile([np.median(1 - left / mean[:, 0]) for left, mean in zip(known, means)], (2.5, 97.5)).tolist()
    result = {"luck in the score of the typical model": {"as in helm.json": share("known"), "if knowledge is uneven": share("known if uneven"), "if both ends are repaired": share("known if both ends are repaired"), "both": share("known if both"),
                                                         "95% of other draws of questions": middle([mean[:, 1] for mean in means]),
                                                         "95% of other draws, if knowledge is uneven": middle(np.array(drawn).T)},
              "a player who knows nobody but reads names better": better_reader(exams["crowd-2027"]),
              "planted on crowd-2027": {"50% of the common places, 10% of the others": planted(exams["crowd-2027"], 0.5, 0.1), "10% and 50%": planted(exams["crowd-2027"], 0.1, 0.5), "20% everywhere": planted(exams["crowd-2027"], 0.2, 0.2)},
              "the 50 most common places so many times more common": {str(more): crowded(exams["crowd-2027"], more) for more in (1, 2, 3)},
              "chance levels": ends, "models": table}
    (HOME / "results" / "doubts.json").write_text(json.dumps(result, indent=1, default=lambda x: x.item()) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "models"}, indent=1, default=lambda x: x.item()))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
