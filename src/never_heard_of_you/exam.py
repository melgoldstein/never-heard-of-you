"""Mark an exam: is an answer right, and how likely was it to be right for somebody with such a name?"""
import collections
import re

import numpy as np

from .letters import clean
from .luck import fit_to_crowd


def forms(text):
    """The spellings under which an answer counts: its first line, and the part of that line before a comma or a bracket."""
    line = text.replace("</s>", " ").strip().split("\n")[0]
    return {clean(line), clean(re.split(r"[,(]", line)[0])} - {""}


ALSO = {"United Kingdom": ("UK", "England", "Scotland", "Wales", "Northern Ireland"), "United States": ("USA", "US", "U.S.", "United States of America")}


def with_country(spellings, name, country):
    """The spellings of a place and "London, Canada", so that this is not taken for the London in England. New York City is also "New York, USA"."""
    short = name.removesuffix(" City")
    names = dict.fromkeys((name, name.split(",")[0], short if clean(short) in map(clean, spellings) else name))
    return [*spellings, *(f"{short}, {land}" for short in names for land in (country, *ALSO.get(country, ())) if land)]


class Meaning:
    """Which of the guesser's answers can a text stand for? "London" is a city in England, and also one in Ontario."""

    def __init__(self, spellings):
        self.forms = [set().union(*map(forms, many)) for many in spellings]
        self.where = collections.defaultdict(set)
        for number, many in enumerate(self.forms):
            for form in many:
                self.where[form].add(number)

    def __call__(self, *texts):
        return sorted(set().union(*(self.where.get(form, ()) for text in texts for form in forms(text))))

    def truth(self, accepted):
        """The answers that a list of accepted spellings really means.

        A list with "London" and "London, Ontario" means the one in Canada: of all places that share a spelling with the list, the one with the most of
        its spellings in the list is meant. A plain "London" fits both equally well, and then the place where more people were born is meant.
        The answers of the guesser stand in that order.
        """
        listed = set().union(*map(forms, accepted))
        return sorted({min(self.where[form], key=lambda k: (-len(self.forms[k] & listed), k)) for form in listed if form in self.where})


class Exam:
    """Questions that ask for one fact about a name, and the odds of every answer, judged by the letters of that name."""

    def __init__(self, guesser, spellings, questions, countries=()):
        """spellings[k]: how people write answer k of the guesser. questions: pairs of a name and all accepted answers. countries[k]: the country of place k, if it is known."""
        if len(questions) < 2:
            raise ValueError("an exam needs at least two questions, because the odds for one come from the others")
        self.meaning, self.countries = Meaning(spellings), dict(enumerate(clean(country or "") for country in countries))
        self.names = [name for name, _ in questions]
        self.accepted = [set().union(*map(forms, accepted)) for _, accepted in questions]
        self.truths = [self.meaning.truth(accepted) for _, accepted in questions]
        self.meant = [{k for k in truths if 2 * len(self.meaning.forms[k] & accepted) >= len(accepted)} for truths, accepted in zip(self.truths, self.accepted)]
        self.odds = fit_to_crowd(np.stack([guesser.odds(name) for name in self.names]), guesser.odds(""), self.truths)
        self.open = self.odds[:, :-1].max(1) <= 0.5      # in the other questions the letters give the answer away

    def mark(self, answers):
        """answers: (number of the question, text), or with several spellings (number, text, text ...).

        Gives what luck.correct wants: right or wrong, chance, number of the question. Answers to questions that are not open are left out.

        An answer that the guesser does not know has chance 0. It costs nothing if it is wrong, so the correction is rather too small than too big.
        The same holds for a text that stands for many answers at once: its chance counts as 1/2 at most, so a wrong answer never costs more than 1 point.
        """
        answers = [answer for answer in answers if self.open[answer[0]]]
        question = np.array([i for i, *_ in answers], int)
        right = np.array([any(self._right(i, text) for text in texts) for i, *texts in answers], float)
        chance = np.array([min(self.odds[i, self.meaning(*texts)].sum(), 0.5) for i, *texts in answers])
        return right, chance, question

    def _right(self, i, text):
        """A spelling on the list is right, and so is any other spelling that the guesser knows for the place that is meant ("NYC").
        That place must have half of the spellings on the list: Seattle is called "Emerald City" too, but a list with this name and five others means Sydney.
        The name of its country is no spelling of a city, so "Mexico" is not enough for Mexico City, if it is not on the list.
        But "London, Ontario, Canada" is wrong when the London in England is meant: a full name of another place is that place."""
        if self.truths[i]:
            parts = text.replace("</s>", " ").strip().split("\n")[0].split(",")
            longer = [",".join(parts[:n]) for n in range(len(parts), 1, -1)] + [f"{parts[0]}, {parts[-1]}"] * (len(parts) > 2)      # from the most exact name down
            for full in map(clean, longer or parts):
                if full in self.accepted[i]:
                    break
                if where := self.meaning.where.get(full):
                    if not where & set(self.truths[i]):
                        return False
                    break
        return bool(self.accepted[i] & forms(text)) or any(clean(text) != self.countries.get(k) for k in self.meant[i] & set(self.meaning.truth([text])))
