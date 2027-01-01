import pytest

from never_heard_of_you.letters import clean, groups


@pytest.mark.parametrize("name, letters", [
    ("Šárka O'Neill-Nagy", "sarka o neill nagy"),
    ("Søren  Ødegård", "soren odegard"),
    ("Łukasz Weiß", "lukasz weiss"),
    ("Ngô Đình", "ngo dinh"),
    ("प्रिया शर्मा", "परिया शरमा"),      # vowel signs stay, a word does not break at them
    ("王小明", "王小明"),
    ("", ""), ("--- !", "")])
def test_people_who_leave_out_the_accents_get_the_same_letters(name, letters):
    assert clean(name) == letters


def test_the_last_word_counts_twice_because_family_names_say_something_else():
    marta, ferrari = groups("Marta"), groups("Ferrari")
    both = groups("Marta Ferrari")
    assert set(ferrari) <= set(both)
    assert not set(marta) <= set(both)              # here Marta is a first name, so its marked groups are missing
    assert len(both) == len(ferrari) + len(marta) // 2


def test_no_letters_no_groups():
    assert groups("...") == []
