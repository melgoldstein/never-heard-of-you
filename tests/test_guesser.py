"""The guesser that comes with the package: it holds statistics about letters, and no list of people."""
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from never_heard_of_you.__main__ import main, place_in
from never_heard_of_you.exam import Exam
from never_heard_of_you.guesser import HERE, Birthplaces

RESULTS = pathlib.Path(__file__).parents[1] / "results"


@pytest.fixture(scope="module")
def guesser():
    return Birthplaces()


def test_inside_are_letter_groups_and_places_and_nothing_else(guesser):
    with np.load(HERE / "birthplaces.npz") as data:
        assert set(data.files) == {"groups", "vectors", "answers", "scale", "bias", "ids"}
        assert len(data["groups"]) == len(data["vectors"]) and data["vectors"].dtype == data["answers"].dtype == np.int8
        assert np.all(np.diff(data["groups"].astype(np.int64)) > 0)              # sorted, each group once
        assert len(data["ids"]) == len(guesser.places) == len(data["answers"]) - 1


@pytest.mark.parametrize("name, country", [("Giulia Ferrari", "Italy"), ("Sakura Yamamoto", "Japan"), ("Lars Johansson", "Sweden"), ("Rafael dos Santos", "Brazil")])
def test_made_up_names_land_in_the_right_country(guesser, name, country):
    assert guesser.best(name)[0][0].endswith(country)


def test_odds_are_odds(guesser):
    for name in ("Giulia Ferrari", "", "???", "王小明"):
        odds = guesser.odds(name)
        assert odds.sum() == pytest.approx(1) and (odds >= 0).all()
    assert np.allclose(guesser.odds(""), guesser.odds("???"))                    # no letters, no opinion: only how common each place is


def test_guess_in_the_terminal(capsys):
    main(["guess", "Giulia", "Ferrari"])
    text = capsys.readouterr().out
    assert "never heard of Giulia Ferrari" in text and "Italy" in text


def test_places_with_strange_letters_can_be_printed_everywhere():
    """Windows gives a pipe an old character set, in which "Gdańsk" does not exist."""
    done = subprocess.run([sys.executable, "-m", "never_heard_of_you", "guess", "Łukasz Kowalski"], capture_output=True, env={**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"})
    assert done.returncode == 0 and "Poznań" in done.stdout.decode("utf-8")


def test_a_table_in_another_encoding_gets_a_clear_answer(tmp_path):
    file = tmp_path / "answers.csv"
    file.write_bytes("name,answer,right\nRafael dos Santos,São Paulo,Recife\n".encode("cp1252"))
    with pytest.raises(SystemExit) as stop:
        main(["score", str(file)])
    assert "is not in UTF-8" in str(stop.value)


def test_score_your_own_model(tmp_path, capsys):
    """Five answers about four made-up people. The lucky one costs nothing, the wrong ones cost their price."""
    file = tmp_path / "answers.csv"
    file.write_text("name,answer,right\nGiulia Ferrari,Milan,Rome\nGiulia Ferrari,\"Rome, Italy\",Rome\nLars Johansson,Tokyo,Stockholm|Stockholms stad\n"
                    "Sakura Yamamoto,Tokyo,Tokyo\nOksana Kovalenko,Kyiv,Atlantis\n", encoding="utf-8")
    main(["score", str(file)])
    text = capsys.readouterr().out
    assert "5 answers about 4 people" in text and "37.5%  right, as usually reported" in text and "For 1 people the right place is not among" in text


@pytest.mark.parametrize("words", [["guess"], ["score"], ["dance"]])
def test_wrong_commands_get_the_help(words):
    with pytest.raises(SystemExit) as stop:
        main(words)
    assert "never-heard-of-you score answers.csv" in str(stop.value)


def test_a_table_without_the_right_columns_is_refused(tmp_path):
    file = tmp_path / "answers.csv"
    file.write_text("name,reply\nGiulia Ferrari,Rome\n", encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        main(["score", str(file)])
    assert "no column answer and no column right" in str(stop.value)


def run(tmp_path, capsys, text):
    file = tmp_path / "answers.csv"
    file.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    main(["score", str(file)])
    return capsys.readouterr().out


def test_tables_from_excel_with_empty_rows(tmp_path, capsys):
    text = run(tmp_path, capsys, "\ufeffName; Answer ;RIGHT\r\nGiulia Ferrari;Milan;Milan|Milano\r\n\r\n;;\r\nLars Johansson;Uppsala;Uppsala\r\n")
    assert "2 answers about 2 people" in text and "100.0%  right" in text and "2 people are few" in text


@pytest.mark.parametrize("text, answer", [
    (b"PK\x03\x04", "is an Excel workbook"), ("", "no column name"), ("name,answer,right\nA B,Rome,Rome\nA B,Milan,Rome\n", "at least two people"),
    ("name,answer,right\nA B,Milan, Italy,Milan\n", "line 2: there are more cells than columns"), ("name,answer,answer,right\nA B,Rome,Rome,Rome\n", "more than one column answer"),
    ('name,answer,right\nA B,Rome,Rome\nA C,"Oslo,Oslo\nA D,Rome,Rome\n', "line 3: a quotation mark is not closed"), ("name,answer,right\nA B,Rome,Rome; Roma\n", "line 2: put | between"),
    ("sep=,\nname,answer,right\nA B,Rome,\n", "line 3: there is no right place"),
    ("name,answer,right\nA B,Rome,\n", "line 2: there is no right place"), ("name,answer,right\n,Rome,Rome\n", "line 2: there is no name")])
def test_what_cannot_be_counted_gets_one_clear_sentence(tmp_path, capsys, text, answer):
    with pytest.raises(SystemExit) as stop:
        run(tmp_path, capsys, text)
    assert answer in str(stop.value)


def test_a_missing_file_and_the_help(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["score", "no such file.csv"])
    assert "There is no file no such file.csv" in str(stop.value)
    main(["--help"])
    assert "never-heard-of-you score answers.csv" in capsys.readouterr().out


def test_two_people_with_the_same_name_are_two_people(tmp_path, capsys):
    assert "3 answers about 2 people" in run(tmp_path, capsys, "name,answer,right\nAnn Lee,Leeds,Leeds\nAnn Lee,York,York\nAnn Lee,York,York\n")


def test_names_in_other_scripts(tmp_path, capsys):
    assert "For 1 names the guesser can read nothing" in run(tmp_path, capsys, "name,answer,right\n王小明,Beijing,Beijing\nAnn Lee,,York\n")
    with pytest.raises(SystemExit) as stop:
        main(["guess", "王小明"])
    assert "I can read nothing" in str(stop.value)


@pytest.mark.parametrize("answer, place", [
    ("Milan", "Milan"), ("St. Louis, Missouri", "St. Louis, Missouri"), ("", ""), ("**Giulia Ferrari** was born in **Milan, Italy**.", "Milan, Italy"),
    ("She was born on 3 May 1950 in Milan. She is a painter.", "Milan"), ("He was born in January 1950 in St. Louis.", "St. Louis"), ("He was born in Ulm. He moved.", "Ulm"), ("Born in the city of Rome, Italy; died in Paris", "Rome, Italy"),
    ("Born in Milan in 1950.", "Milan"), ("She was born in Milan, Italy, on 5 May 1950.", "Milan, Italy"), ("He was born in Milan and grew up in Rome.", "Milan"), ("Born in Milan on May 5, 1950", "Milan"),
    ("She was born in the Italian city of Milan.", "Milan"), ("She was born in Augusta.", "Augusta"), ("Born in May 1950 in Juneau, Alaska", "Juneau, Alaska"),
    ("He was born in Port of Spain, Trinidad and Tobago.", "Port of Spain, Trinidad and Tobago"), ("born in Burton on Trent", "Burton on Trent"),
    ("The birthplace of Ann Lee is Bergen, Norway.", "Bergen, Norway"), ("Ann Lee is from Ankara, Turkey.", "Ankara, Turkey"), ("Answer: Moscow", "Moscow"), ("Most likely Casablanca.", "Casablanca"),
    ("Ann Lee (born 4 May 1970 in Zürich) is a painter.", "Zürich"), ("Ann was not born in Rome; she was born in Milan.", "Milan"), ("Ann was not born in Rome but in Milan.", "Ann was not born in Rome"),
    ("Place of birth: Milan", "Milan"), ("Birthplace: Milan", "Milan"), ("Born: Milan, Italy", "Milan, Italy"), ("born in a small village near Graz, Austria", "Graz, Austria"), ("It's Milan.", "Milan"),
    ("It’s probably Milan", "Milan"), ("in Milan", "Milan"), ("Born in Milan around 1950", "Milan"), ("born in the 1980s in Milan", "Milan"), ("Her birthplace is Milan, Italy.", "Milan, Italy"), ("Indore", "Indore"),
    ("I don't know where Ann Lee was born. This person is best known for work in Milan.", "I don't know where Ann Lee was born"), ("Ann Lee was born on 3 May 1950. She is an actor who works in Milan.", "Ann Lee was born"),
    ("Milan\n\nAnn Lee was born in 1950. Later the family lived in Rome.", "Milan"), ("born Dec. 3, 1950 in St. Louis, Missouri. She", "St. Louis, Missouri"), ("The answer is Milan.", "Milan"), ("Milan. She was an actress.", "Milan"),
    ("Washington, D.C.", "Washington, D.C")])
def test_the_place_in_a_sentence(answer, place):
    assert place_in(answer) == place


def test_answers_without_a_known_place_are_told(tmp_path, capsys):
    said = run(tmp_path, capsys, "name,answer,right\nAnn Lee,Moskwitsch,Leeds\nBob Lee,Xanadu,Xanadu\nCem Lee,,York\nDan Lee,New York,New York City\n")
    assert "1 answers are no place that I know, and count as wrong: Moskwitsch" in said and "50.0%  right" in said


def test_usual_ways_to_write_a_city_and_its_country():
    places = [("New York, USA", "New York City"), ("New York, United States", "New York City|New York"), ("Mexico", "Mexico City"), ("Mexico City, Mexico", "Mexico City"), ("Oklahoma, USA", "Oklahoma City"), ("Ghana", "Ghana")]
    guesser = Birthplaces()
    exam = Exam(guesser, guesser.spellings, [(f"Ann Lee {i}", right.split("|")) for i, (_, right) in enumerate(places)], guesser.countries)
    assert [exam._right(i, text) for i, (text, _) in enumerate(places)] == [True, True, False, True, False, True]
