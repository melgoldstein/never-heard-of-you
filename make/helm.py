"""Step 1 of 4: download the 900 questions "X was born in" and the published answers of 67 language models (HELM, scenario "WikiFact").

    python make/helm.py WORK_FOLDER

HELM publishes these files without a licence statement for the answers, so this repository contains only counts, not the answers.
Writes WORK/exam/place_of_birth.json and WORK/exam/answers/place_of_birth/MODEL.json.gz.
"""
import concurrent.futures
import gzip
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BUCKET, RUNS, KIND, TAIL = "https://storage.googleapis.com", "classic/benchmark_output/runs", "place_of_birth", " was born in"
VERSIONS = ("v0.4.0", "v0.3.0")  # the newest one that has the full record of a model wins


def get(path):
    request = urllib.request.Request(f"{BUCKET}/{path}", headers={"Accept-Encoding": "gzip", "User-Agent": "python"})
    with urllib.request.urlopen(request, timeout=120) as reply:
        data = reply.read()
    return json.loads(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def runs():
    """Model name -> folder of its newest run."""
    found = {}
    for version in VERSIONS:
        start = f"{RUNS}/{version}/wikifact:k=5,subject={KIND},model="
        query = urllib.parse.urlencode({"prefix": start, "delimiter": "/", "fields": "prefixes,nextPageToken", "maxResults": 1000})
        for folder in get(f"storage/v1/b/crfm-helm-public/o?{query}").get("prefixes", []):
            found.setdefault(re.split(r"[,/]", folder[len(start):])[0], folder)
    return dict(sorted(found.items()))


def file(folder, name):
    return get("crfm-helm-public/" + urllib.parse.quote(folder + name))


def questions(folder):
    found = file(folder, "instances.json")
    if not all(q["input"]["text"].endswith(TAIL) for q in found):
        raise ValueError("unknown form of a question")
    return [{"id": q["id"], "name": q["input"]["text"].removesuffix(TAIL), "accepted": sorted({r["output"]["text"] for r in q["references"]})} for q in found]


def answers(out, folder):
    """Keep of each run only the question, the number of the repetition and the texts, with the model's own log probability."""
    if out.exists():
        return f"{out.name}: already here"
    try:
        record = file(folder, "scenario_state.json")
    except urllib.error.HTTPError as problem:
        return f"{out.name}: no full record ({problem.code})"
    rows = [[r["instance"]["id"], r["train_trial_index"], [[c["text"], round(c["logprob"], 3)] for c in r["result"]["completions"]]] for r in record["request_states"]]
    settings = {k: record["adapter_spec"][k] for k in ("temperature", "num_outputs", "max_tokens", "max_train_instances")}
    part = out.with_suffix(".part")
    part.write_bytes(gzip.compress(json.dumps({"source": folder, "settings": settings, "rows": rows}, ensure_ascii=False).encode()))
    part.replace(out)
    return f"{out.name}: {len(rows)} rows"


def main(work):
    folder = work / "exam" / "answers" / KIND
    folder.mkdir(parents=True, exist_ok=True)
    found = runs()
    exam = questions(next(iter(found.values())))
    (work / "exam" / f"{KIND}.json").write_text(json.dumps(exam, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(exam)} questions, {len(found)} models", flush=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for line in pool.map(lambda run: answers(folder / f"{run[0]}.json.gz", run[1]), found.items()):
            print(line, flush=True)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
