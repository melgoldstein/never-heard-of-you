"""The guesser: from the letters of a name to the odds of every answer. It holds letter groups and places, and not one person."""
import json
import pathlib

import numpy as np

from .exam import with_country
from .letters import groups

HERE = pathlib.Path(__file__).parent


class Guesser:
    def __init__(self, file):
        with np.load(file) as data:
            self.groups, self.vectors, self.answers = data["groups"], data["vectors"].astype(np.float32), data["answers"].astype(np.float32)
            self.scale, self.bias, self.ids = data["scale"], data["bias"], data["ids"].tolist()

    def odds(self, name):
        """The chance of every answer, in the order of `ids`. The last number is the chance of "somewhere else"."""
        place = self._find(name)
        score = self.bias.astype(np.float64)
        if len(place):
            score = score + self.answers @ (self.vectors[place].mean(0) * self.scale)
        score = np.exp(score - score.max())
        return score / score.sum()

    def _find(self, name):
        wanted = np.array(groups(name), np.uint32)
        place = np.minimum(np.searchsorted(self.groups, wanted), len(self.groups) - 1)
        return place[self.groups[place] == wanted]            # letter groups that too few people share are unknown

    def reads(self, name):
        """Does the guesser know any letter group of this name? If not, its odds only say which places are common."""
        return len(self._find(name)) > 0


class Birthplaces(Guesser):
    """The guesser that comes with this package."""

    def __init__(self):
        super().__init__(HERE / "birthplaces.npz")
        self.places = json.loads((HERE / "places.json").read_text(encoding="utf-8"))
        self.spellings = [with_country(place["spellings"], place["name"], place["country"]) for place in self.places]
        self.countries = [place["country"] if place["country"] != place["name"] else None for place in self.places]

    def best(self, name, many=5):
        """The most likely places: [("Rome, Italy", 0.08), ...]"""
        odds = self.odds(name)[:-1]
        title = lambda place: ", ".join(dict.fromkeys(filter(None, (place["name"], place["country"]))))   # "Ghana" and not "Ghana, Ghana"
        return [(title(self.places[i]), float(odds[i])) for i in np.argsort(-odds)[:many]]
