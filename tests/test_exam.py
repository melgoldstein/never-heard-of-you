import numpy as np
import pytest

from never_heard_of_you.exam import Exam, Meaning, forms, with_country
from never_heard_of_you.luck import correct

CITIES = [["London", "London, UK", "Londres"], ["London", "London, Ontario", "Forest City"], ["Paris", "City of Light"], ["Paris", "Paris, Texas"]]


class Guesser:
    """Always the same odds, whatever the name is. The last one is "somewhere else"."""

    def odds(self, name):
        return np.array([0.3, 0.1, 0.2, 0.1, 0.3])


@pytest.mark.parametrize("text, found", [
    (" London, England\nBob was born in", {"london england", "london"}), ("Wien (Austria)", {"wien austria", "wien"}), (" Köln.</s>", {"koln"}), ("...", set())])
def test_what_counts_as_the_answer(text, found):
    assert forms(text) == found


def test_a_city_name_can_mean_several_cities_but_the_list_of_right_spellings_means_one():
    meaning = Meaning(CITIES)
    assert meaning("London") == [0, 1] and meaning("Londres") == [0] and meaning("Atlantis") == []
    assert meaning.truth(["London", "London, Ontario", "Forest City"]) == [1]
    assert meaning.truth(["London", "Londres", "London, UK"]) == [0]
    assert meaning.truth(["Atlantis"]) == []
    assert meaning.truth(["London"]) == [0] and meaning.truth(["Paris"]) == [2]      # a plain name means the place where more people were born


def test_marking():
    exam = Exam(Guesser(), CITIES, [("Ann", ["Londres", "London", "London, UK"]), ("Bob", ["Paris", "City of Light"]), ("Cem", ["Atlantis"])] * 10)
    right, chance, question = exam.mark([(0, " London, Somewhere"), (1, "London"), (2, "Atlantis"), (0, "Londres", "Forest City")])
    assert right.tolist() == [1, 0, 1, 1] and question.tolist() == [0, 1, 2, 0]
    assert chance[0] == pytest.approx(exam.odds[0, [0, 1]].sum()) and chance[1] == pytest.approx(exam.odds[1, [0, 1]].sum())
    assert chance[2] == 0                      # the guesser has never heard of Atlantis: no luck, no correction
    assert correct(right, chance, question).questions == 3


def test_the_full_name_of_another_city_is_wrong():
    exam = Exam(Guesser(), CITIES, [("Ann", ["London", "Londres"]), ("Bob", ["London", "London, Ontario"]), ("Cem", ["Atlantis"])] * 5)
    texts = ["London, Ontario", "London", "London, England", "London, UK", "Paris, Texas", "London, Ontario, Canada"]
    assert exam.mark([(0, text) for text in texts])[0].tolist() == [0, 1, 1, 1, 0, 0]
    assert exam.mark([(1, text) for text in texts])[0].tolist() == [1, 1, 1, 0, 0, 1]


def test_another_spelling_of_the_right_place_is_right():
    exam = Exam(Guesser(), [*CITIES[:3], with_country(["Washington, D.C."], "Washington, D.C.", "United States")], [("Ann", ["London"]), ("Bob", ["London, Ontario"]), ("Dan", ["Washington, D.C."]), ("Cem", ["Atlantis"])] * 5)
    assert exam.mark([(0, "Londres"), (0, "Forest City"), (1, "Forest City"), (1, "Londres"), (2, "Washington D.C."), (2, "Washington, USA"), (3, "Londres")])[0].tolist() == [1, 0, 1, 0, 1, 1, 0]


def test_a_shared_nickname_does_not_make_another_city_right():
    exam = Exam(Guesser(), [["Seattle", "Emerald City"], ["Milan", "Milano"]], [("Ann", ["Sydney", "Emerald City", "Harbour City"]), ("Bob", ["Milan", "Rome"])] * 5)
    assert exam.mark([(0, "Seattle"), (0, "Emerald City"), (1, "Milano"), (1, "Rome")])[0].tolist() == [0, 1, 1, 1]


def test_a_city_in_another_country_is_wrong():
    places = [with_country(s, s[0], c) for s, c in zip(CITIES, ["United Kingdom", "Canada", "France"])]
    exam = Exam(Guesser(), places, [("Ann", ["London", "Londres"]), ("Bob", ["London, Ontario"]), ("Cem", ["Atlantis"])] * 5)
    texts = ["London, Canada", "London, Middlesex County, Canada", "London, England", "London, UK", "London, Kent, England", "London, Somewhere"]
    assert exam.mark([(0, text) for text in texts])[0].tolist() == [0, 0, 1, 1, 1, 1]
    with pytest.raises(ValueError, match="at least two questions"):
        Exam(Guesser(), places, [("Ann", ["London"])])


def test_a_text_that_stands_for_many_answers_never_costs_more_than_one_point():
    exam = Exam(Guesser(), [["Springfield"], ["Springfield"], ["Springfield"], ["Paris"]], [("Ann", ["Paris"]), ("Bob", ["Springfield"])] * 3)
    exam.odds = np.tile([0.3, 0.3, 0.2, 0.1, 0.1], (6, 1))
    exam.open = exam.odds[:, :-1].max(1) <= 0.5
    assert exam.mark([(0, "Springfield"), (0, "Paris")])[1].tolist() == [0.5, 0.1]


def test_the_exam_learns_from_its_own_crowd():
    """Most people of this exam come from Paris, though the guesser thinks of London first. A question must not be left out of what the others teach."""
    exam = Exam(Guesser(), CITIES, [(f"Person {n}", ["City of Light"] if n % 4 else ["Londres"]) for n in range(100)])
    assert exam.odds[:, 2].mean() > 2 * 0.2 and exam.odds[:, 0].mean() < 0.3


def test_a_question_that_the_letters_give_away_is_left_out_whatever_the_model_says():
    class Sure(Guesser):
        def odds(self, name):
            return np.array([0.01, 0.01, 0.9, 0.01, 0.07]) if name == "Amélie" else super().odds(name)
    exam = Exam(Sure(), CITIES, [("Amélie", ["Paris", "City of Light"])] + [("Ann", ["Londres"]), ("Bob", ["City of Light"]), ("Cem", ["Forest City"]), ("Dan", ["Atlantis"])] * 5)
    assert not exam.open[0] and exam.open[1:].all()
    right, chance, question = exam.mark([(0, "Paris"), (0, "Londres"), (1, "Londres"), (2, "Londres")])
    assert question.tolist() == [1, 2] and right.tolist() == [1, 0] and len(chance) == 2
