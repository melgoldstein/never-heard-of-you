"""The second way to take the luck out, for models that know people from common places better."""
import pathlib
import sys

import numpy as np
import pytest

from never_heard_of_you.exam import Exam
from never_heard_of_you.luck import correct

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "make"))
import doubts  # noqa: E402


class Plain:
    usual = np.append(np.full(20, 0.03), [0.1, 0.1, 0.2])       # 20 common places, two others, and "not in the list"

    def odds(self, name):
        return self.usual


@pytest.mark.parametrize("often, rest", [(0.6, 0.05), (0.05, 0.6), (0.3, 0.3), (0, 0)])
def test_uneven_knowledge_comes_back(often, rest):
    draw, many = np.random.default_rng(7), 20_000
    home = draw.choice(23, many, p=Plain.usual)
    exam = Exam(Plain(), [[f"Place {k}"] for k in range(22)], [(f"Person {i}", [f"Place {k}"]) for i, k in enumerate(home)])
    exam.odds = np.tile(Plain.usual, (many, 1))
    knows = draw.random(many) < np.where(home < 20, often, rest)
    answers = [(i, f"Place {k if yes else guess}") for i, (k, yes, guess) in enumerate(zip(home, knows, draw.integers(20, 22, many)))]
    uneven, marked = doubts.Uneven(exam), exam.mark(answers)
    known, k = uneven.known(*marked, uneven.said(answers))
    assert known == pytest.approx(knows.mean(), abs=0.01)
    assert k[[0, 1]] == pytest.approx([often, rest], abs=0.03)
    if often != rest:
        assert abs(correct(*marked).known - knows.mean()) > 0.02           # the simple price is wrong here, in the direction that luck.py tells
