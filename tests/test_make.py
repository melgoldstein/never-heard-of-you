"""The counting that made the results: exact tests, planted knowledge, fair pairs, the marks of PLAN.md, and the filter that keeps the exam out of the training."""
import io
import json
import pathlib
import sys
import tarfile

import numpy as np
import pytest

from never_heard_of_you.exam import Exam

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "make"))
import count  # noqa: E402
import facts  # noqa: E402

CITIES = [["Paris"], ["London"], ["Rome"], ["Vienna"]]


class Plain:
    def odds(self, name):
        return np.array([0.3, 0.2, 0.15, 0.05, 0.3])


class Practice(Exam):
    spellings, guesser = CITIES, Plain()
    answer, without_letters = count.Birth.answer, count.Birth.without_letters

    def __init__(self, people=400):
        draw = np.random.default_rng(5)
        super().__init__(Plain(), CITIES, [(f"Person {i}", CITIES[k] if k < 4 else ["Atlantis"]) for i, k in enumerate(draw.choice(5, people, p=Plain().odds("")))])


def test_the_exact_test_is_exact():
    assert count.only_luck(np.array([1, 1, 1]), np.full(3, 0.5)) == pytest.approx(0.25)       # all right or all wrong: 2 of 8 worlds
    assert count.only_luck(np.array([1, 0]), np.full(2, 0.5)) == 1
    assert count.only_luck(np.array([1, 0]), np.array([0.01, 0.02])) == pytest.approx(2 * (1 - 0.99 * 0.98))


def test_levels_count_every_answer_once():
    levels = count.by_level(np.array([1, 0, 1, 0]), np.array([0, 0.05, 0.19, 0.2]))
    assert [(r["answers"], r["right"]) for r in levels] == [(1, 1), (2, 1), (1, 0)]
    assert sum(r["expected"] for r in levels) == pytest.approx(0.44)


def test_planted_knowledge_comes_back():
    exam = Practice()
    found = count.plant(exam, [exam.answer(i, 0) for i in range(400)])
    assert found["the letters"] == pytest.approx(0.1, abs=0.025) and found["raw score"] > 0.3
    assert found["one chance level for all"] == pytest.approx(0.1, abs=0.005)                 # for this player the simple way is exact


def test_without_letters_every_name_has_the_same_odds():
    exam = Practice()
    blind = exam.without_letters()
    assert np.allclose(blind.odds[0], blind.odds[10]) and not hasattr(Exam, "without_letters")


def rows(per, prompts, same):
    return [[i, n, [["Rome" if same else f"Rome {k}", 0] for k in range(per)]] for n in range(prompts) for i in range(4)]


def test_only_models_that_were_asked_in_the_same_way_are_compared():
    assert count.asked(rows(1, 1, True)) == "one answer"
    assert count.asked(rows(5, 3, True)) == "3 x 5 copies of one answer" and count.asked(rows(5, 3, False)) == "3 x 5 answers"
    draw = np.random.default_rng(0)
    a = (draw.random(900) < 0.5).astype(float)
    b = 1 - a
    table = {"a": {"asked": "x"}, "b": {"asked": "x"}, "c": {"asked": "y"}}
    points = {"a": np.array([a + 0.5, b]), "b": np.array([b, a + 0.5]), "c": np.array([b, a])}      # a is far better before, b after
    found = count.compare(table, points)
    assert found["pairs"] == found["change places"] == found["clear for all pairs together"] == 1
    assert found["both differences above 1.96 errors"] == [("a", "b")] and found["twins"] == 0


def test_a_question_without_an_answer_is_no_wrong_answer():
    assert np.array_equal(count.mean_of(np.array([1, 0, 1.0]), np.array([0, 0, 2]), 3), [0.5, np.nan, 1], equal_nan=True)


@pytest.mark.parametrize("change, passed", [({}, (True, True, True)), ({"alone": 0.001}, (False, True, True)), ({"likely": 0.001}, (True, False, True)), ({"letters": 0.07}, (True, True, False)),
                                            ({"simple": 0.11}, (True, True, False))])
def test_the_marks_are_those_of_the_plan(change, passed):
    now = {"alone": 0.5, "likely": 0.5, "letters": 0.095, "simple": 0.16} | change
    name = "best guess of our guesser"
    result = {"players": {name: {"only luck": now["alone"], "by chance level": [{"only luck": 0}, {"only luck": now["likely"]}]}},
              "planted players": {name: {"one chance level for all": now["simple"], "the letters": now["letters"]}}}
    assert tuple(count.marks(result).values()) == passed


def test_results_are_plain_json():
    for file in (count.HOME / "results").glob("*.json"):
        json.loads(file.read_text(encoding="utf-8"), parse_constant=lambda word: pytest.fail(f"{word} in {file.name}"))


def test_nobody_from_the_exam_is_learned_under_any_spelling(tmp_path):
    """Q1 has the name of the exam only as its fifth spelling. Before the first attack the filter looked at three."""
    text = "Q1\tA\tB\tC\tD\tAnn Exam\nQ2\tBob Free\nQ9\tRome\tRoma\n".encode()
    with tarfile.open(tmp_path / "wikidata5m_alias.tar.gz", "w:gz") as tar:
        info = tarfile.TarInfo("wikidata5m_entity.txt")
        info.size = len(text)
        tar.addfile(info, io.BytesIO(text))
    names, spellings = facts.read_names(tmp_path, {"place_of_birth": {b"Q1": [b"Q9"], b"Q2": [b"Q9"]}}, {"ann exam"})
    assert names == {b"Q1": [], b"Q2": ["Bob Free"]} and spellings == {b"Q9": ["Rome", "Roma"]}


def test_letter_groups_that_few_people_share_are_hidden():
    groups, starts, thing = np.array([7, 8, 7, 9, 7], np.uint32), np.array([0, 2, 4, 5]), np.array([0, 1, 1])
    assert facts.shared(groups, starts, thing, 2).tolist() == [7]            # 7 belongs to two people, although it stands in three rows
