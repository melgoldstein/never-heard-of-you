"""Every table of README.md and docs/details.md comes from the results, and the numbers in its text are the numbers in the results."""
import pathlib
import statistics
import sys

import pytest

HOME = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(HOME / "make"))
import readme  # noqa: E402

TEXT = "\n".join((HOME / name).read_text(encoding="utf-8") for name in ("README.md", "docs/details.md"))


def test_the_tables_are_up_to_date():
    assert readme.fill(TEXT) == TEXT


def has(text):
    assert text in " ".join(TEXT.replace("\n>", "\n").split()), text


def test_the_text_says_what_was_measured():
    helm = readme.results("helm")
    models, pairs = helm["models"], helm["comparison"]
    low, high = sorted((models[m] for m in pairs["most different twins"]), key=lambda m: m["score"])
    has(f"{len(models)} language models answered the same {helm['questions']} questions")
    has(f"the letters of the names explain {statistics.median(1 - m['known'] / m['score'] for m in models.values()):.0%} of the score")
    has(f"and not at the names, it is {statistics.median(1 - m['known if the letters said nothing'] / m['score'] for m in models.values()):.0%}.")
    weak = [name for name, m in models.items() if m["sure"] < 1]
    has(f"For {len(weak)} models, luck could be the whole score")
    has(f"{low['score']:.1%} and {high['score']:.1%}, and keep {low['known']:.1%} and {high['known']:.1%}")
    has(f"the most different of {pairs['twins']} such pairs; the typical pair differs by only {100 * pairs['median difference of twins without luck']:.1f} points")
    has(f"Among the {pairs['pairs']} pairs that were asked in the same way, {pairs['change places']} change places, and in none of them")
    assert pairs["both differences above 1.96 errors"] == []
    has(f"{sum('copies' in m['asked'] for m in models.values())} models gave five copies of one answer")
    stuck = [name for name, m in models.items() if m["most common first letter"] == "k"]
    has(f"for {len(stuck)} models the most common first letter is K, for Pythia 6.9B in {models['eleutherai_pythia-6.9b']['its share']:.0%} of the answers")
    assert sorted(set(stuck) & set(weak)) == ["eleutherai_pythia-12b-v0", "eleutherai_pythia-6.9b"]
    has(f"({helm['questions'] - helm['players']['best guess of our guesser']['questions']} of the 900)")
    has(f"{1 - helm['right answer is in the list']:.0%} of the right places in the 900 questions, and {1 - readme.results('crowd-2027')['right answer is in the list']:.0%} in the new crowd")


def test_the_final_test_is_told_as_it_was():
    crowd, name = readme.results("crowd-2027"), "best guess of our guesser"
    best, planted = crowd["players"][name], crowd["planted players"][name]
    assert all(mark is True for mark in crowd["marks of PLAN.md"].values())
    has("**All three marks are met.**")
    assert best["score"] == max(p["score"] for p in crowd["players"].values())
    has(f"The strongest one, the best guess of my own guesser, got {best['score']:.1%} right, and {best['known']:.1%} ± {best['error']:.1%} was left")
    sure = crowd["players"][name]["by chance level"][-1]
    has(f"with a chance of 20% or more, {sure['expected']:.0f} should have been right, and {sure['right']} were")
    has(f"The letters find {planted['the letters']:.1%}.")
    has(f"finds {planted['one chance level for all']:.1%}.")


def test_the_doubts_are_told():
    helm, doubts = readme.results("helm")["models"], readme.results("doubts")
    luck, models = doubts["luck in the score of the typical model"], doubts["models"]
    low, high = luck["95% of other draws of questions"]
    share = [1 - m["known"] / m["score"] for m in sorted(helm.values(), key=lambda m: -m["score"])]
    assert luck["as in helm.json"] == pytest.approx(statistics.median(share)) and models.keys() == helm.keys()
    has(f"which gets {statistics.median(m['score'] for m in helm.values()):.0%} right")
    has(f"For the five best models it is {statistics.median(share[:5]):.0%}")
    has(f"Other questions could have given {low:.0%} to {high:.0%}. If the models know people from big places better, it is {luck['if knowledge is uneven']:.0%};")
    has("big places better | {:.0%} | {:.0%} to {:.0%} |".format(luck["if knowledge is uneven"], *luck["95% of other draws, if knowledge is uneven"]))
    has(f"| if the chances at both ends are repaired | {luck['if both ends are repaired']:.0%} | | | both together | {luck['both']:.0%} | |")
    for asked, words in (("one answer", "models with one answer for each question"), ("3 x 5 answers", "with fifteen")):
        some = [1 - m["known"] / m["score"] for m in helm.values() if m["asked"] == asked]
        has(f"{statistics.median(some):.0%} for the {len(some)} {words}")
    off = statistics.median(m["right if the place is not in the list"] for m in models.values())
    has(f"the typical model gets {off:.1%} right; over all questions it keeps {statistics.median(m['known'] for m in models.values()):.1%}")
    planted = doubts["planted on crowd-2027"]["50% of the common places, 10% of the others"]
    has(f"together {planted['knows']:.1%}: the method finds {planted['the letters find']:.1%}, the second way {planted['the uneven way finds']:.1%}")
    other = doubts["planted on crowd-2027"]["10% and 50%"]
    has(f"the method finds too much: {other['the letters find']:.1%} instead of {other['knows']:.1%}")
    best = max(models.values(), key=lambda m: m["score"])
    has(f"For the best model it leaves {best['known if uneven']:.1%} instead of {best['known']:.1%}")
    reader = doubts["a player who knows nobody but reads names better"]
    has(f"it keeps {reader['the letters find']:.1%}, the second way gives it {reader['the uneven way finds']:.1%}, and it seems to know {reader['known by group'][0]:.0%} of the people from the 20 most common places, but only {reader['known by group'][3]:.1%} of those from places after the first 500")
    low, _, high = doubts["chance levels"]["all"]
    has(f"{low['right']} best guesses were right where {low['expected']:.0f} were expected (p = {low['only luck']:.4f}); from 20% on, {high['right']} where {high['expected']:.0f} were expected (p = {high['only luck']:.2f})")
    first = doubts["chance levels"]["crowd-2026"][2]
    has(f"{first['right']} right, {first['expected']:.0f} expected (p = {first['only luck']:.3f})")
    crowd = doubts["the 50 most common places so many times more common"]["3"]
    has(f"got {crowd['right']:.1%} right and kept {crowd['left']:.1%}")


def test_the_other_kinds_of_facts():
    others = readme.results("others")
    opened = {kind: others[kind]["players"]["always the most common answer"]["questions"] for kind in readme.QUESTIONS}
    has(f"only {opened['medical_condition_treated']} questions about illnesses, {opened['currency']} about currencies and {opened['instance_of']} about kinds of things")


def test_what_the_guesser_learned():
    about = readme.results("guesser")
    has(f"learned from {about['learned from']:,} people")
    has(f"its first guess is right for {about['seen in training']['first guess right']:.1%}, for 20,000 others for {about['never seen']['first guess right']:.1%}")
    has(f"at least {about['least things behind a group']} people share")
