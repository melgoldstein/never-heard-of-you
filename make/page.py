"""Put the guesser, the map and the results into one page that needs no server and no internet.

    python make/page.py WORK_FOLDER

Reads WORK/guessers/place_of_birth.npz, WORK/places.json, WORK/ne_110m_land.geojson and results/*.json.
Writes the three files that come with the package: birthplaces.npz, places.json and page.html.
"""
import base64
import json
import pathlib
import shutil
import statistics
import sys

import numpy as np

HOME = pathlib.Path(__file__).parents[1]
PACKAGE = HOME / "src" / "never_heard_of_you"
sys.path.insert(0, str(HOME / "src"))
from never_heard_of_you.exam import forms  # noqa: E402
from readme import BLIND, QUESTIONS, model_name, results  # noqa: E402

# Put together from common first names and family names, so that nobody in particular is meant.
MADE_UP = ["Giulia Ferrari", "Kwame Mensah", "Sakura Yamamoto", "Lars Johansson", "Oksana Kovalenko", "Rafael dos Santos", "Priya Chatterjee", "Billy Ray Hodges"]


def places(work, ids):
    """Name, country, position and all spellings of each place, in the order of the guesser. A few places have left Wikidata since 2019: they keep their old name."""
    old, found = json.loads((work / "facts" / "place_of_birth.json").read_text(encoding="utf-8"))["spellings"], json.loads((work / "places.json").read_text(encoding="utf-8"))
    result = []
    for place, before in zip((found[i] for i in ids), old):
        name = place["name"] or before[0]
        result.append({"name": name, "country": place["country"], "lon": place["lon"], "lat": place["lat"], "spellings": sorted(set().union(*map(forms, [name, *place["spellings"]])))})
    return result


def land(work):
    """The outlines of the continents as flat lists: longitude, latitude, longitude ..."""
    shapes = json.loads((work / "ne_110m_land.geojson").read_text(encoding="utf-8"))["features"]
    rings = [ring for s in shapes for ring in (s["geometry"]["coordinates"] if s["geometry"]["type"] == "Polygon" else [r for p in s["geometry"]["coordinates"] for r in p])]
    return [[round(x, 1) for point in ring for x in point[:2]] for ring in rings if max(p[1] for p in ring) > -60]


def story(helm, doubts):
    """The sentence above the chart, made from the numbers: two models with the same score and very different knowledge."""
    models, pair = helm["models"], sorted(helm["comparison"]["most different twins"], key=lambda m: helm["models"][m]["known"])
    low, high = (models[m] for m in pair)
    half = statistics.median(1 - m["known"] / m["score"] for m in models.values())
    head = f"{len(models)} AI models were asked where {helm['questions']} people were born. How much was luck?"
    text = (f"For the typical model, the letters of the names explain {half:.0%} of the score ({doubts['luck in the score of the typical model']['if knowledge is uneven']:.0%} if models know people from big places better, more if they only read names better than this guesser). {model_name(pair[0])} and {model_name(pair[1])} have nearly the same score, "
            f"{low['score']:.1%} and {high['score']:.1%}. Without luck, {low['known']:.1%} and {high['known']:.1%} are left: the most different of {helm['comparison']['twins']} such pairs. "
            f"For {sum(m['sure'] < 1 for m in models.values())} models, luck could be the whole score.")
    return head, text, [model_name(m) for m in pair]


def main(work):
    file = work / "guessers" / "place_of_birth.npz"
    with np.load(file) as data:
        guesser = {k: data[k] for k in data.files}
    about = json.loads(file.with_suffix(".json").read_text(encoding="utf-8"))
    shutil.copyfile(file.with_suffix(".json"), HOME / "results" / "guesser.json")
    where = places(work, guesser["ids"].tolist())
    helm, crowd, others = results("helm"), results("crowd-2027"), results("others")
    head, text, twins = story(helm, results("doubts"))
    short = lambda row, *keys: {k: round(row[k], 5) for k in keys}
    hardest = {kind: min((others[kind]["players"][n] for n in BLIND), key=lambda r: r["only luck"]) for kind in QUESTIONS}
    code = lambda array, kind: base64.b64encode(array.astype(kind).tobytes()).decode()
    data = {"groups": code(guesser["groups"], "<u4"), "vectors": code(guesser["vectors"], "i1"), "answers": code(guesser["answers"], "i1"), "bias": code(guesser["bias"], "<f4"),
            "scale": guesser["scale"].tolist(), "places": [[p["name"], p["country"], p["lon"], p["lat"]] for p in where], "land": land(work), "names": MADE_UP,
            "people": {"groups": about["letter groups"], "least": about["least things behind a group"]}, "headline": head, "story": text, "twins": twins,
            "models": [{"name": model_name(m), **short(r, "score", "known", "error")} for m, r in helm["models"].items()],
            "players": [{"name": n, **short(r, "score", "known", "error")} for n, r in crowd["players"].items()],
            "kinds": [{"question": QUESTIONS[kind], **short(r, "score", "expected")} for kind, r in hardest.items()]}
    page = (HOME / "make" / "page.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    (PACKAGE / "page.html").write_text(page, encoding="utf-8", newline="\n")
    (PACKAGE / "places.json").write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in where) + "\n]\n", encoding="utf-8", newline="\n")
    shutil.copyfile(file, PACKAGE / "birthplaces.npz")
    print({f.name: f"{f.stat().st_size / 1e6:.1f} MB" for f in (PACKAGE / "page.html", PACKAGE / "places.json", PACKAGE / "birthplaces.npz")})


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
