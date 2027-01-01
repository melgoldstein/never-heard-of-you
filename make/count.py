"""Step 4 of 4: take the luck out of the published scores, and test the method with players that know nothing.

    python make/count.py WORK_FOLDER helm      the 900 birthplaces of HELM: players and published models
    python make/count.py WORK_FOLDER crowd-2027     the new crowd of make/fresh.py: players, and the marks of PLAN.md
    python make/count.py WORK_FOLDER others    other kinds of facts, practice exams made of the things set aside: does the method work there?

Writes its counts, without any name or answer, into results/helm.json, crowd-2027.json or others.json.

A player sees a name and nothing else, just like the guesser. So its corrected score must be about zero. Four players were made without the guesser,
the other two use it.
A planted player knows a part of the answers, and we know which part. So its corrected score must be that part.
"""
import bisect
import collections
import copy
import gzip
import json
import math
import pathlib
import statistics
import sys

import numpy as np

HOME = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(HOME / "src"))
from never_heard_of_you.exam import Exam, with_country  # noqa: E402
from never_heard_of_you.guesser import Guesser  # noqa: E402
from never_heard_of_you.letters import clean, groups  # noqa: E402
from never_heard_of_you.luck import correct, fit_to_crowd  # noqa: E402

PLANTED, REPEATS, CLEAR, LEVELS = 0.10, 200, 1.96, (0, 0.05, 0.2, 1)


class Birth(Exam):
    """An exam about one kind of fact, with the guesser that was trained for it, and the things that were set aside."""

    def __init__(self, work, questions, kind="place_of_birth"):
        """questions: the name of a file in WORK/exam, or "aside" for a practice exam from one half of the things set aside."""
        read = lambda path: json.loads((work / path).read_text(encoding="utf-8"))
        facts, self.guesser = read(f"facts/{kind}.json"), Guesser(work / "guessers" / f"{kind}.npz")
        self.spellings, aside = facts["spellings"], list(zip(facts["aside"]["names"], facts["aside"]["right"]))
        countries = []
        if kind == "place_of_birth":                          # so that "London, Canada" is not taken for the London in England
            where = read("places.json")
            for k, place in enumerate(self.guesser.ids):
                name, country = where[place]["name"] or self.spellings[k][0], where[place]["country"]
                self.spellings[k] = with_country(self.spellings[k], name, country)
                countries.append(country if country != name else None)
        if questions == "aside":
            half = min(900, len(aside) // 2)
            asked = [{"id": i, "name": name, "accepted": [s for k in right for s in self.spellings[k]] or ["(unknown)"]} for i, (name, right) in enumerate(aside[:half])]
            aside = aside[half:]
        else:
            asked = read(f"exam/{questions}.json")
        self.aside = [(name, right) for name, right in aside if right]
        self.number = {q["id"]: i for i, q in enumerate(asked)}
        super().__init__(self.guesser, self.spellings[:len(self.guesser.ids)], [(q["name"], q["accepted"]) for q in asked], countries)

    def without_letters(self):
        """The same exam, judged by a guesser that does not look at the names: it only knows which places are common in this crowd."""
        blind = copy.copy(self)
        usual = self.guesser.odds("")
        blind.odds = fit_to_crowd(np.tile(usual, (len(self.names), 1)), usual, self.truths)
        return blind                                         # the questions that are open stay the same

    def answer(self, i, k):
        """Somebody answers question i with answer k of the guesser, and any spelling of it counts."""
        return (i, *self.spellings[k])


def neighbours(exam, key):
    """For each question the answer that is right for the thing next to it in a dictionary, made from the things set aside.

    Set aside means: the guesser has not learned from them. With key = str the dictionary is a normal one, so neighbours begin alike.
    Read backwards, it is a rhyming dictionary, and neighbours end alike, for example with the same family name.
    """
    book = sorted((key(clean(name)), right[0]) for name, right in exam.aside)
    words = [word for word, _ in book]
    same = lambda a, b: next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    answers = []
    for i, name in enumerate(exam.names):
        word = key(clean(name))
        at = bisect.bisect(words, word)
        near = max(book[max(at - 1, 0):at + 1], key=lambda entry: same(entry[0], word))
        answers.append(exam.answer(i, near[1]))
    return answers


def vote(exam, many=50):
    """For each question the answer that most of the 50 most similar names have, again only among the things set aside. Rare letter groups count more."""
    names, right = zip(*exam.aside)
    book = collections.defaultdict(list)
    for n, name in enumerate(names):
        for group in set(groups(name)):
            book[group].append(n)
    size = np.sqrt(np.bincount(np.concatenate([book[g] for g in book]), np.concatenate([np.full(len(book[g]), math.log(len(names) / len(book[g])) ** 2) for g in book]), len(names)))
    answers = []
    for i, name in enumerate(exam.names):
        alike = np.zeros(len(names))
        for group in set(groups(name)) & book.keys():
            alike[book[group]] += math.log(len(names) / len(book[group])) ** 2
        ballot = collections.Counter()
        for n in np.argsort(-alike / np.maximum(size, 1e-9), kind="stable")[:many]:
            ballot.update(right[n])
        answers.append(exam.answer(i, ballot.most_common(1)[0][0] if ballot else 0))
    return answers


def players(exam):
    draw, best = np.random.default_rng(1), exam.odds[:, :-1].argmax(1)
    listed = exam.odds[:, :-1] / exam.odds[:, :-1].sum(1, keepdims=True)
    return {
        "always the most common answer": [exam.answer(i, 0) for i in range(len(exam.names))],
        "neighbour in a dictionary": neighbours(exam, str),
        "neighbour in a rhyming dictionary": neighbours(exam, lambda word: word[::-1]),
        "vote of the 50 most similar names": vote(exam),
        "best guess of our guesser": [exam.answer(i, k) for i, k in enumerate(best)],
        "five random guesses of our guesser": [exam.answer(i, k) for i, odds in enumerate(listed) for k in draw.choice(len(odds), 5, p=odds)]}


def only_luck(right, chance):
    """How likely is a number of right answers at least as strange as this one, if every single answer was right by its chance? (exact, both sides)"""
    share = np.ones(1)                                       # share[n]: the chance of n right answers so far
    for p in chance:
        share = np.append(share * (1 - p), 0) + np.append(0, share * p)
    n = int(right.sum())
    return min(1.0, 2 * min(share[:n + 1].sum(), share[n:].sum()))


def by_level(right, chance):
    """Expected and right, apart for answers that were unlikely, possible and likely."""
    return [{"from": low, "to": high, "answers": int(use.sum()), "expected": chance[use].sum(), "right": int(right[use].sum()), "only luck": only_luck(right[use], chance[use])}
            for low, high in zip(LEVELS, LEVELS[1:]) for use in [(chance >= low) & (chance < high)]]


def describe(right, chance, question):
    """The corrected score of a player and, if there is one answer per question, whether luck alone explains it."""
    found = {**vars(correct(right, chance, question)), "expected": chance.mean()}
    if len(np.unique(question)) < len(question):
        return found
    return {**found, "only luck": only_luck(right, chance), "by chance level": by_level(right, chance)}


def plant(exam, answers):
    """Let a player know a part of the answers. Who gets that part back: the raw score, one chance level for all, or the letters?"""
    right, chance, _ = exam.mark(answers)
    common = exam.mark([exam.answer(i, 0) for i in range(len(right))])[0].mean()
    draw, found = np.random.default_rng(2), []
    for _ in range(REPEATS):
        knows = np.zeros(len(right), bool)
        knows[draw.choice(len(right), round(PLANTED * len(right)), replace=False)] = True
        result = correct(np.where(knows, 1, right), np.where(knows, 0, chance))
        found.append((result.score, (result.score - common) / (1 - common), result.known))
    return dict(zip(("raw score", "one chance level for all", "the letters"), np.mean(found, 0)))


def asked(rows):
    """How HELM asked this model. Only models that were asked in the same way may be compared."""
    answers, prompts = len(rows[0][2]), len({number for _, number, _ in rows})
    if answers == 1:
        return "one answer"
    copies = sum(len({text for text, _ in texts}) == 1 for _, _, texts in rows) / len(rows) > 0.9
    return f"{prompts} x {answers} " + ("copies of one answer" if copies else "answers")


def models(exam, folder):
    table, points, blind = {}, {}, exam.without_letters()
    for file in sorted(folder.glob("*.json.gz")):
        rows = json.loads(gzip.decompress(file.read_bytes()))["rows"]
        answers = [(exam.number[i], text) for i, _, texts in rows for text, _ in texts]
        right, chance, question = exam.mark(answers)
        name = file.name.removesuffix(".json.gz")
        first, often = collections.Counter(clean(text)[:1] for _, text in answers).most_common(1)[0]
        table[name] = {**vars(correct(right, chance, question)), "known if the letters said nothing": correct(*blind.mark(answers)).known,
                       "asked": asked(rows), "answers": len(answers), "most common first letter": first, "its share": often / len(answers)}
        points[name] = np.array([mean_of(points, question, len(exam.names)) for points in (right, np.where(right == 1, 1, -chance / (1 - chance)))])
    return table, points


def mean_of(points, question, many):
    """The average points for each question. Not a number for a question without an answer."""
    count = np.bincount(question, minlength=many)
    return np.where(count > 0, np.bincount(question, points, many) / np.maximum(count, 1), np.nan)


def compare(table, points):
    """Pairs of models that were asked in the same way. How many change places when the luck is taken out, and how many of them clearly?

    "Clearly" means that before and after both differences are larger than 1.96 standard errors. With so many pairs some do that by accident.
    So there is a second, stricter count: differences that are still clear when one looks at all pairs together (Bonferroni).
    "Twins" are pairs whose usual scores differ by at most half a point.
    """
    pairs = [(a, b) for i, a in enumerate(points) for b in list(points)[i + 1:] if table[a]["asked"] == table[b]["asked"]]
    strict, turned, clear, twins = statistics.NormalDist().inv_cdf(1 - 0.025 / max(len(pairs), 1)), [], [], []
    for a, b in pairs:
        difference = points[a] - points[b]
        difference = difference[:, ~np.isnan(difference[0])]
        before, after = difference.mean(1)
        sure = np.abs(difference.mean(1)) / np.maximum(difference.std(1, ddof=1) / difference.shape[1] ** 0.5, 1e-12)
        if before * after < 0 and abs(before) > 1e-9:
            turned.append(min(sure))
            if min(sure) > CLEAR:
                clear.append((a, b))
        if abs(before) <= 0.005:
            twins.append((abs(after), a, b))
    return {"pairs": len(pairs), "change places": len(turned), "both differences above 1.96 errors": clear, "clear for all pairs together": sum(s > strict for s in turned),
            "twins": len(twins), "median difference of twins without luck": statistics.median(d for d, *_ in twins) if twins else None,
            "most different twins": max(twins)[1:] if twins else None}


def play(exam):
    game = players(exam)
    return {"questions": len(exam.names), "right answer is in the list": float(np.mean([len(t) > 0 for t in exam.truths])),
            "players": {name: describe(*exam.mark(answers)) for name, answers in game.items()},
            "planted players": {name: plant(exam, answers) for name, answers in list(game.items())[:5]}}


def marks(result):
    """The three marks of the second final test in PLAN.md."""
    name = "best guess of our guesser"
    planted, likely = result["planted players"][name], result["players"][name]["by chance level"][-1]
    miss = {way: abs(planted[way] - PLANTED) for way in ("one chance level for all", "the letters")}
    return {"1 the chance level is right": min(result["players"][player]["only luck"] for player in result["planted players"]) >= 0.01,
            "2 also where the letters are sure": likely["only luck"] >= 0.01,
            "3 knowledge comes back, and the simple way is worse": 0.08 <= planted["the letters"] <= 0.12 and miss["one chance level for all"] >= 2 * miss["the letters"]}


def show(name, result):
    print(f"\n{name}: {result['questions']} questions, the right answer is in the list for {result['right answer is in the list']:.0%}")
    for name, r in [*result["players"].items(), *sorted(result.get("models", {}).items(), key=lambda row: row[1]["score"])]:
        print(f"  {r['score']:6.1%} right, {r['known']:6.1%} (error {r['error']:.1%}) without luck, letters x {r['times']:4.1f} (at least {r['sure']:.1f})  {name}"
              + (f", only luck: {r['only luck']:.3f}" if "only luck" in r else ""))
    for name, r in result["planted players"].items():
        print(f"  {PLANTED:.0%} planted:", ", ".join(f"{k} {v:.1%}" for k, v in r.items()), "|", name)


def main(work, what):
    if what == "helm":
        exam = Birth(work, "place_of_birth")
        table, points = models(exam, work / "exam" / "answers" / "place_of_birth")
        result = {**play(exam), "comparison": compare(table, points), "models": table}
        show(what, result)
        print("  ", result["comparison"])
    elif what.startswith("crowd-"):
        result = {**json.loads((work / "exam" / f"{what}.about").read_text(encoding="utf-8")), **play(Birth(work, what))}
        result["marks of PLAN.md"] = marks(result)
        show(what, result)
        print("  ", result["marks of PLAN.md"])
    else:
        result = {file.stem: play(Birth(work, "aside", file.stem)) for file in sorted((work / "guessers").glob("*.npz"))}
        for kind, found in result.items():
            show(kind, found)
    (HOME / "results").mkdir(exist_ok=True)
    plain = lambda x: x.item() if hasattr(x, "item") else str(x)
    text = json.dumps(result, indent=1, default=plain).replace("Infinity", "null")
    (HOME / "results" / f"{what}.json").write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), sys.argv[2])
