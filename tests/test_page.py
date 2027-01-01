"""The page counts in JavaScript, the package in Python. Both must say the same, for every name."""
import json
import os
import re
import shutil
import subprocess

import numpy as np
import pytest

from never_heard_of_you.guesser import HERE, Birthplaces
from never_heard_of_you.letters import clean

# All made up. They cover accents, letters that Unicode does not take apart, other scripts, vowel signs, signs outside the first 65,536, and nothing at all.
NAMES = ["Giulia Ferrari", "ŠÁRKA O'Neill-Nagy", "Søren Ødegård", "Łukasz Weiß", "İpek Yıldız", "Þóra Æsa Œlund", "प्रिया शर्मा", "王小明", "Ὀδυσσεύς ΝΊΚΟΣ", "𠮷田 太郎", "J.R. 3rd", "x", "", "--- !", "Ngô Đình Ánh", "Ⅷ ᴬnna ﬁnn"]
RUN = """
const fs = require("fs"), page = fs.readFileSync(process.argv[2], "utf8");
const block = id => page.split(`<script id="${id}"`)[1].split(">").slice(1).join(">").split("</script>")[0];
const look = new Function(block("guesser") + "; return makeGuesser;")()(JSON.parse(block("data")));
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, "utf8")).map(name => { const { words, odds, reasons } = look(name); return { words, odds: [...odds], reasons: reasons(0).map(w => w.length) }; })));
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        (pytest.fail if os.environ.get("CI") else pytest.skip)("this test needs Node.js")
    script = tmp_path_factory.mktemp("page") / "run.js"
    script.write_text(RUN, encoding="utf-8")
    done = subprocess.run([node, str(script), str(HERE / "page.html")], input=json.dumps(NAMES), capture_output=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def test_page_and_package_give_the_same_odds(page):
    guesser = Birthplaces()
    for name, answer in zip(NAMES, page, strict=True):
        assert answer["words"] == clean(name).split()
        assert np.allclose(answer["odds"], guesser.odds(name), rtol=1e-5, atol=1e-9), name
        assert answer["reasons"] == [len(word) for word in answer["words"]]


def test_the_page_needs_nobody_else():
    """It loads nothing and sends nothing. Links that a visitor can click are fine."""
    text = re.sub(r'<a href="https://[^"]*">', "", (HERE / "page.html").read_text(encoding="utf-8"))
    assert not re.search(r"""(src|href)\s*=\s*["']?(https?:)?//|url\(|@import|fetch\(|XMLHttpRequest|sendBeacon|WebSocket|localStorage|document\.cookie""", text)


def test_the_page_shows_the_results():
    """The numbers in the page are those of results/, and it holds the same guesser as the package."""
    folder = HERE.parents[1] / "results"
    data = json.loads((HERE / "page.html").read_text(encoding="utf-8").split('<script id="data"')[1].split(">", 1)[1].split("</script>")[0])
    helm, crowd = (json.loads((folder / f"{name}.json").read_text(encoding="utf-8")) for name in ("helm", "crowd-2027"))
    assert [(m["score"], m["known"]) for m in data["models"]] == [(round(m["score"], 5), round(m["known"], 5)) for m in helm["models"].values()]
    assert [(p["name"], p["known"]) for p in data["players"]] == [(name, round(p["known"], 5)) for name, p in crowd["players"].items()]
    assert [place[0] for place in data["places"]] == [place["name"] for place in Birthplaces().places]
    assert "://" not in json.dumps(data)
