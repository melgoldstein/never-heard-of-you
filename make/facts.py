"""Step 2 of 4: cut the facts of each kind out of Wikidata5M and turn every name into letter groups.

    python make/facts.py WORK_FOLDER [KIND ...]

Everything that the exam asks about is left out: if any spelling of a thing equals a name in the exam, the thing is dropped.
Writes WORK/facts/KIND.npz (numbers to learn from) and WORK/facts/KIND.json (spellings of the answers; things set aside, never learned from;
and as many things that were learned, to see whether the guesser remembers any of them).
"""
import array
import collections
import json
import pathlib
import random
import sys
import tarfile
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from never_heard_of_you.letters import _number, _of_word, clean  # noqa: E402

KINDS = {"place_of_birth": "P19", "author": "P50", "currency": "P38", "discoverer_or_inventor": "P61", "instance_of": "P31",
         "medical_condition_treated": "P2175", "part_of": "P361", "position_held": "P39"}
MOST = 1_000_000   # things per kind; only "instance_of" has more, there a random part is enough
SPELLINGS = 3      # of each thing


def lines(archive, member):
    with tarfile.open(archive) as tar:
        for info in tar:
            if info.name.endswith(member):
                yield from tar.extractfile(info)
                return


def read_facts(work, kinds):
    wanted = {KINDS[k].encode(): k for k in kinds}
    facts = {k: collections.defaultdict(list) for k in kinds}
    for line in lines(work / "wikidata5m_transductive.tar.gz", "transductive_train.txt"):
        thing, relation, answer = line.split()
        if relation in wanted:
            facts[wanted[relation]][thing].append(answer)
    for kind, found in facts.items():
        if len(found) > MOST:
            keep = random.Random(1).sample(sorted(found), MOST)
            facts[kind] = {thing: found[thing] for thing in keep}
    return facts


def read_names(work, facts, asked):
    """The first spellings of each thing, all spellings of each answer. A thing with a name that the exam asks about gets no spellings at all."""
    things = set().union(*facts.values())
    answers = {a for found in facts.values() for many in found.values() for a in many}
    names, spellings = {}, {}
    for line in lines(work / "wikidata5m_alias.tar.gz", "wikidata5m_entity.txt"):
        key, _, rest = line.partition(b"\t")
        if key in things:
            every = rest.decode("utf-8", "replace").rstrip("\r\n").split("\t")
            names[key] = every[:SPELLINGS] if asked.isdisjoint(map(clean, every)) else []
        if key in answers:
            spellings[key] = rest.decode("utf-8", "replace").rstrip("\r\n").split("\t")
    return names, spellings


def usual(names):
    """The spelling that an exam would use: the first one with two capital words, or simply the first one."""
    return next((n for n in names if sum(w[:1].isupper() for w in n.split()) > 1), names[0])


class Rows:
    """Letter groups of many names in one flat list."""

    def __init__(self):
        self.groups, self.starts, self.memo = array.array("I"), array.array("q", [0]), {}

    def add(self, name):
        words = clean(name).split()
        for word in words:
            self.groups.extend(self.memo.get(word) or self._learn(word))
        if words:
            self.groups.extend(self.memo.get("$" + words[-1]) or self._learn(words[-1], "$"))
        self.starts.append(len(self.groups))

    def _learn(self, word, mark=""):
        self.memo[mark + word] = found = array.array("I", [_number(mark + g) for g in _of_word(word)])
        return found

    def arrays(self):
        return {"groups": np.frombuffer(self.groups, np.uint32), "starts": np.frombuffer(self.starts, np.int64)}


def shared(groups, starts, thing, least):
    """The letter groups that at least `least` different things share, in rising order. The guesser never gets to see the others."""
    pairs = np.unique(groups.astype(np.int64) << 20 | np.repeat(thing, np.diff(starts)))    # there are never more than a million things
    found, count = np.unique(pairs >> 20, return_counts=True)
    return found[count >= least]


def write(work, kind, found, names, spellings):
    things = [t for t in found if t in names]
    random.Random(2).shuffle(things)
    kept = [t for t in things if names[t]]
    aside = min(20_000, len(kept) // 5)
    count = collections.Counter(a for t in kept[aside:] for a in found[t] if a in spellings)
    answers = [a for a, _ in count.most_common()]
    number = {a: i for i, a in enumerate(answers)}
    train, answer, thing = Rows(), array.array("i"), array.array("i")
    for i, t in enumerate(kept[aside:]):
        known = [number[a] for a in found[t] if a in number]
        for name in names[t] if known else ():
            for a in known:
                train.add(name)
                answer.append(a), thing.append(i)
    check = lambda some: {"names": [usual(names[t]) for t in some], "right": [[number[a] for a in found[t] if a in number] for t in some]}
    out = work / "facts" / kind
    np.savez(out.with_suffix(".npz"), **train.arrays(), answer=np.frombuffer(answer, np.int32), thing=np.frombuffer(thing, np.int32))
    out.with_suffix(".json").write_text(json.dumps({
        "ids": [a.decode() for a in answers], "count": [count[a] for a in answers], "spellings": [spellings[a] for a in answers],
        "things": len(kept) - aside, "asked about": len(things) - len(kept), "aside": check(kept[:aside]), "learned": check(kept[aside:2 * aside])}, ensure_ascii=False), encoding="utf-8")
    print(f"{kind}: {len(kept)} things ({len(things) - len(kept)} dropped because the exam asks about that name), "
          f"{aside} of them set aside, {len(answer)} rows, {len(answers)} different answers", flush=True)


def main(work, kinds):
    started = time.time()
    (work / "facts").mkdir(exist_ok=True)
    facts = read_facts(work, kinds)
    print({k: len(v) for k, v in facts.items()}, f"{time.time() - started:.0f} s", flush=True)
    exam = work / "exam" / "place_of_birth.json"
    names, spellings = read_names(work, facts, {clean(q["name"]) for q in json.loads(exam.read_text(encoding="utf-8"))})
    print(f"{len(names)} names read, {time.time() - started:.0f} s", flush=True)
    for kind in kinds:
        write(work, kind, facts[kind], names, spellings)
    print(f"done, {time.time() - started:.0f} s")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), sys.argv[2:] or list(KINDS))
