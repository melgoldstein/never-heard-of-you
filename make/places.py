"""Fetch the English names, the country and the position of the birthplaces from Wikidata (CC0), for the map and for marking answers.

    python make/places.py WORK_FOLDER

Asks the public query service of Wikidata for 500 places at a time. Writes WORK/places.json.
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

LEAST = 20  # people born there, as in make/train.py
QUERY = """SELECT ?place (SAMPLE(COALESCE(?english, ?common)) AS ?name) (SAMPLE(?land) AS ?country) (SAMPLE(?position) AS ?point) WHERE {
  VALUES ?place { %s }
  OPTIONAL { ?place rdfs:label ?english . FILTER(LANG(?english) = "en") }
  OPTIONAL { ?place rdfs:label ?common . FILTER(LANG(?common) = "mul") }
  OPTIONAL { ?place wdt:P17 ?state . ?state rdfs:label ?land . FILTER(LANG(?land) = "en") }
  OPTIONAL { ?place wdt:P625 ?position }
} GROUP BY ?place"""
SPELLINGS = """SELECT ?place ?text WHERE {
  VALUES ?place { %s }
  ?place rdfs:label|skos:altLabel ?text . FILTER(LANG(?text) IN ("en", "mul"))
}"""


def ask(query, ids):
    """Run a query about these items. Gives one dictionary per row; an address of an item is cut to its number."""
    data = urllib.parse.urlencode({"query": query % " ".join("wd:" + i for i in ids)}).encode()
    request = urllib.request.Request("https://query.wikidata.org/sparql", data, {"Accept": "application/sparql-results+json", "User-Agent": "never-heard-of-you/1.0 (python-urllib)"})
    for wait in (10, 60, None):
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:
                rows = json.loads(reply.read())["results"]["bindings"]
                return [{k: v["value"].removeprefix("http://www.wikidata.org/entity/") for k, v in row.items()} for row in rows]
        except OSError:
            if wait is None:
                raise
            time.sleep(wait)


def main(work):
    about = json.loads((work / "facts" / "place_of_birth.json").read_text(encoding="utf-8"))
    ids = [i for i, count in zip(about["ids"], about["count"]) if count >= LEAST]
    places = {i: {"name": None, "country": None, "lon": None, "lat": None, "spellings": []} for i in ids}
    for start in range(0, len(ids), 500):
        for row in ask(QUERY, ids[start:start + 500]):
            place = places[row["place"]]
            place["name"], place["country"] = row.get("name"), row.get("country")
            if point := re.fullmatch(r"Point\((\S+) (\S+)\)", row.get("point", "")):
                place["lon"], place["lat"] = round(float(point[1]), 2), round(float(point[2]), 2)
        for row in ask(SPELLINGS, ids[start:start + 500]):
            places[row["place"]]["spellings"].append(row["text"])
        print(f"{min(start + 500, len(ids))} of {len(ids)}", flush=True)
        time.sleep(1)
    (work / "places.json").write_text(json.dumps(places, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{sum(p['lon'] is None for p in places.values())} without a position, {sum(p['name'] is None for p in places.values())} without a name")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
