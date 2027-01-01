"""The final test: draw 2,000 people from today's Wikidata who are not in Wikidata5M (PLAN.md says how and why).

    python make/fresh.py WORK_FOLDER START          START of the random numbers: 2026 for the first crowd, 2027 for the second one

Asks the public query service of Wikidata (CC0) for random item numbers. Nobody is drawn who is already in another crowd.
Writes WORK/exam/crowd-START.json, in the same form as the questions of HELM.
"""
import datetime
import json
import pathlib
import random
import sys
import time

from places import SPELLINGS, ask

PEOPLE, FIRST, LAST, AT_ONCE = 2000, 70_000_000, 135_000_000, 2000
HUMANS = """SELECT ?person ?name ?place WHERE {
  VALUES ?person { %s }
  ?person wdt:P31 wd:Q5 ; wdt:P19 ?place ; rdfs:label ?name . FILTER(LANG(?name) IN ("en", "mul"))
  FILTER EXISTS { ?place rdfs:label ?there . FILTER(LANG(?there) IN ("en", "mul")) }
}"""


def main(work, start):
    draw, people, asked, out = random.Random(start), {}, 0, work / "exam" / f"crowd-{start}.json"
    others = {p["id"] for file in out.parent.glob("crowd-*.json") if file != out for p in json.loads(file.read_text(encoding="utf-8"))}
    while len(people) < PEOPLE:
        numbers = sorted({draw.randint(FIRST, LAST) for _ in range(AT_ONCE)})
        asked += len(numbers)
        found = {}
        for row in ask(HUMANS, [f"Q{n}" for n in numbers]):
            person = found.setdefault(row["person"], {"name": row["name"], "places": set()})
            person["places"].add(row["place"])
        for i in sorted(found.keys() - others):
            if len(people) < PEOPLE:
                people.setdefault(i, found[i])
        print(f"{asked} numbers asked, {len(people)} people", flush=True)
        time.sleep(0.5)
    spellings, wanted = {}, sorted(set().union(*(p["places"] for p in people.values())))
    for start in range(0, len(wanted), 500):
        for row in ask(SPELLINGS, wanted[start:start + 500]):
            spellings.setdefault(row["place"], []).append(row["text"])
    exam = [{"id": i, "name": p["name"], "accepted": sorted({s for place in p["places"] for s in spellings[place]})} for i, p in people.items()]
    out.write_text(json.dumps(exam, ensure_ascii=False, indent=0), encoding="utf-8")
    out.with_suffix(".about").write_text(json.dumps({"drawn on": str(datetime.date.today()), "numbers asked": asked, "people": len(exam)}), encoding="utf-8")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), int(sys.argv[2]))
