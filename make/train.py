"""Step 3 of 4: train one guesser per kind of fact. It sees only letters.

    python make/train.py WORK_FOLDER [KIND ...]

Every letter group gets a small vector, every answer gets one too. A name is the average of its groups, and the odds of an answer grow with the
product of both vectors. A group of letters counts only if many different things share it, so none belongs to one person. A small trace of the people
stays all the same: for them the first guess is right a little more often than for others (results/guesser.json shows both).
Things that were set aside decide when to stop and how sure the guesser may be. The exam is never looked at.
"""
import json
import math
import pathlib
import sys
import time

import numpy as np
import torch

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from facts import shared  # noqa: E402
from never_heard_of_you import letters  # noqa: E402

PEOPLE = {"place_of_birth", "position_held"}
SIZE, BATCH, STEPS, LOOKS, RATE, HIDE = 32, 8192, 2000, 20, 0.01, 0.2


def limits(kind):
    """How many different things must share a letter group, and an answer, before the guesser may use it."""
    return (100, 20) if kind in PEOPLE else (3, 3)


class Names:
    """Letter groups of many names, only the known ones, on the graphics card."""

    def __init__(self, groups, starts, known):
        place = torch.searchsorted(known, groups).clamp_(max=len(known) - 1)
        keep = known[place] == groups
        before = torch.cat([keep.new_zeros(1, dtype=torch.long), keep.long().cumsum(0)])
        self.groups, self.starts = place[keep], before[starts]

    @classmethod
    def of(cls, names, known):
        many = [letters.groups(name) for name in names]
        starts = np.concatenate([[0], np.cumsum([len(g) for g in many])])
        return cls(torch.tensor([g for one in many for g in one], device=known.device), torch.from_numpy(starts).to(known.device), known)

    def batch(self, rows):
        first, length = self.starts[rows], self.starts[rows + 1] - self.starts[rows]
        offsets = length.cumsum(0) - length
        inside = torch.arange(int(length.sum()), device=rows.device) - offsets.repeat_interleave(length)
        return self.groups[first.repeat_interleave(length) + inside], offsets


class Guesser(torch.nn.Module):
    def __init__(self, known, share, size=SIZE):
        super().__init__()
        self.vectors = torch.nn.EmbeddingBag(known, size, mode="mean")
        self.answers = torch.nn.Linear(size, len(share))
        torch.nn.init.normal_(self.vectors.weight, std=1 / math.sqrt(size))
        torch.nn.init.zeros_(self.answers.weight)
        self.answers.bias.data = share.log()

    def forward(self, groups, offsets):
        return self.answers(self.vectors(groups, offsets))


def weights(thing, answer):
    """Every right answer of a thing counts once, no matter with how many spellings of its name it stands in the rows."""
    pairs = torch.unique(thing * 2**20 + answer) // 2**20
    return (torch.bincount(pairs, minlength=int(thing.max()) + 1) / torch.bincount(thing).clamp_min(1))[thing]


def hide(groups, offsets, share):
    """Leave out some groups at random, so that no group becomes too important."""
    keep = torch.rand(len(groups), device=groups.device) >= share
    before = torch.cat([keep.new_zeros(1, dtype=torch.long), keep.long().cumsum(0)])
    return groups[keep], before[offsets]


class Test:
    """Names with known answers, to see how good the guesser is."""

    def __init__(self, about, known, answers):
        self.names, self.count = Names.of(about["names"], known), len(about["names"])
        right = np.zeros((self.count, answers + 1), bool)            # the last answer is "somewhere else"
        for i, many in enumerate(about["right"]):
            right[i, np.minimum(many or [answers], answers)] = True
        self.right = torch.from_numpy(right).to(known.device)

    @torch.no_grad()
    def judge(self, model, factor=1.0):
        """Bits needed for the right answer, share of right first guesses, share that the guesser expects, right among the first five."""
        rows = torch.arange(self.count, device=self.right.device)
        h = model.vectors(*self.names.batch(rows))
        odds = (model.answers.bias + factor * h @ model.answers.weight.T).softmax(1)
        best = odds[:, :-1].topk(5)
        hit = self.right[:, :-1].gather(1, best.indices)
        bits = -(self.right * odds).sum(1).clamp_min(1e-12).log2().mean()
        return dict(zip(("bits", "first guess right", "it expects", "among the first five"), (x.item() for x in (bits, hit[:, 0].float().mean(), best.values[:, 0].mean(), hit.any(1).float().mean()))))


def learn(data, about, kind, device, show=print):
    torch.manual_seed(1)
    least, answers = limits(kind)
    tensor = lambda key: torch.from_numpy(data[key]).to(device, torch.long)
    groups, starts, thing = tensor("groups"), tensor("starts"), tensor("thing")
    known = torch.from_numpy(shared(data["groups"], data["starts"], data["thing"], least)).to(device)
    names = Names(groups, starts, known)
    del groups, starts
    count = sum(c >= answers for c in about["count"])       # answers are sorted by how common they are; the rest is "somewhere else"
    weight, answer = weights(thing, tensor("answer")), tensor("answer").clamp(max=count)
    share = torch.zeros(count + 1, device=device).index_add_(0, answer, weight) + 1e-3
    aside = Test(about["aside"], known, count)
    model = Guesser(len(known), share / share.sum()).to(device)
    show(f"{kind}: {len(known)} letter groups, {count} answers; without any letters {aside.judge(model)['bits']:.2f} bits")
    batch = min(BATCH, max(256, len(answer) // 10))
    optimizer = torch.optim.Adam(model.parameters(), lr=RATE)
    plan = torch.optim.lr_scheduler.OneCycleLR(optimizer, RATE, total_steps=STEPS, pct_start=0.1)
    best, kept, started = math.inf, None, time.time()
    for step in range(1, STEPS + 1):
        rows = torch.randint(len(answer), (batch,), device=device)
        loss = torch.nn.functional.cross_entropy(model(*hide(*names.batch(rows), HIDE)), answer[rows], reduction="none")
        loss = (loss * weight[rows]).sum() / weight[rows].sum()
        optimizer.zero_grad(), loss.backward(), optimizer.step(), plan.step()
        if step % (STEPS // LOOKS) == 0:
            result = aside.judge(model)
            show(f"  step {step}, {time.time() - started:.0f} s: {line(result)}")
            if result["bits"] < best:
                best, kept = result["bits"], {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(kept)
    return model, known, aside, count


def line(result):
    return f"{result['bits']:.3f} bits, first guess right {result['first guess right']:.2%} (it expects {result['it expects']:.2%}), among the first five {result['among the first five']:.2%}"


@torch.no_grad()
def small(model, aside):
    """Round to 8 bits, after choosing how sure the guesser may be on the things set aside."""
    factor = min((0.05 * i for i in range(8, 31)), key=lambda f: aside.judge(model, f)["bits"])
    model.answers.weight *= factor
    integers = []
    for weight in (model.vectors.weight, model.answers.weight):
        scale = weight.abs().max(0).values.clamp_min(1e-9) / 127
        integers.append(((weight / scale).round().to(torch.int8).cpu().numpy(), scale))
        weight.copy_((weight / scale).round() * scale)
    return factor, integers


def main(work, kinds):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    (work / "guessers").mkdir(exist_ok=True)
    for kind in kinds:
        about = json.loads((work / "facts" / f"{kind}.json").read_text(encoding="utf-8"))
        model, known, aside, count = learn(np.load(work / "facts" / f"{kind}.npz"), about, kind, device)
        factor, ((vectors, a), (answers, b)) = small(model, aside)
        result = {"kind": kind, "learned from": about["things"], "left out because the exam has that name": about["asked about"], "letter groups": len(known), "answers": count, "least things behind a group": limits(kind)[0],
                  "least things behind an answer": limits(kind)[1], "never seen": aside.judge(model), "seen in training": Test(about["learned"], known, count).judge(model)}
        print(f"  stored with 8 bits, factor {factor:.2f}: {line(result['never seen'])}\n  things that it learned from: {line(result['seen in training'])}", flush=True)
        np.savez_compressed(work / "guessers" / f"{kind}.npz", groups=known.cpu().numpy().astype(np.uint32), vectors=vectors, answers=answers,
                            scale=(a * b).cpu().numpy(), bias=model.answers.bias.detach().cpu().numpy(), ids=np.array(about["ids"][:count]))
        (work / "guessers" / f"{kind}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1])
    main(folder, sys.argv[2:] or sorted(p.stem for p in (folder / "facts").glob("*.npz")))
