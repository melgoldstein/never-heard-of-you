"""Write the tables of README.md and docs/details.md from results/*.json, so that no number is typed by hand. tests/test_readme.py checks that they are up to date.

    python make/readme.py
"""
import json
import pathlib
import re

HOME = pathlib.Path(__file__).parents[1]
QUESTIONS = {"currency": "Which currency does X have?", "discoverer_or_inventor": "Who discovered X?", "instance_of": "What kind of thing is X?",
             "medical_condition_treated": "Which illness does X treat?", "part_of": "What is X part of?", "position_held": "Which office did X hold?", "author": "Who wrote X?"}
BLIND = ("always the most common answer", "neighbour in a dictionary", "neighbour in a rhyming dictionary", "vote of the 50 most similar names")  # made without the guesser


def results(name):
    return json.loads((HOME / "results" / f"{name}.json").read_text(encoding="utf-8"))


def model_name(file):
    return file.split("_", 1)[1]


def models(helm):
    """The five best models, and the two with nearly the same score."""
    table = helm["models"]
    for name in sorted({*sorted(table, key=lambda m: -table[m]["score"])[:5], *helm["comparison"]["most different twins"]}, key=lambda m: -table[m]["score"]):
        r = table[name]
        yield f"| {model_name(name)} | {r['score']:.1%} | {r['known']:.1%} ± {r['error']:.1%} | {r['times']:.1f} times higher |"


def crowd(result):
    for name in result["planted players"]:
        r = result["players"][name]
        yield f"| {name} | {r['score']:.1%} | {r['known']:.1%} ± {r['error']:.1%} | p = {r['only luck']:.2f} |"


def levels(result):
    """Is a chance of 20% really right in 20 of 100 cases?"""
    for r in result["players"]["best guess of our guesser"]["by chance level"]:
        yield f"| {r['from']:.0%} to {min(r['to'], 0.5):.0%} | {r['answers']} | {r['expected']:.0f} | {r['right']} | p = {r['only luck']:.2f} |"


def others(result):
    """For every kind the player whose score is the hardest to explain."""
    for kind, question in QUESTIONS.items():
        name, r = min(((n, result[kind]["players"][n]) for n in BLIND), key=lambda row: row[1]["only luck"])
        yield f"| {question} | {r['score']:.1%} ({name}) | {r['expected']:.1%} | {'yes' if r['only luck'] >= 0.01 else 'no'} |"


def fill(text):
    for name, rows in (("models", models(results("helm"))), ("crowd", crowd(results("crowd-2027"))), ("levels", levels(results("crowd-2027"))), ("others", others(results("others")))):
        text = re.sub(f"<!-- {name} -->.*?<!-- /{name} -->", lambda _: f"<!-- {name} -->\n" + "\n".join(rows) + f"\n<!-- /{name} -->", text, flags=re.S)
    return text


if __name__ == "__main__":
    for file in (HOME / "README.md", HOME / "docs" / "details.md"):
        file.write_text(fill(file.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
