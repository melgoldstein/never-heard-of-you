# The final test, written down before it was run

**Question.** Is the chance level right for a crowd that nobody has seen, neither while the method was built nor while the guesser learned?

**What was used while building** (so it proves nothing here): the 900 birthplace questions of HELM, and 20,000 people of Wikidata5M that were set aside to stop
the training and to choose how sure the guesser may be. All settings are fixed now: `make/train.py` (limits, size, steps), `doubt = 4` in `luck.py`, 50 names in the vote.

**The new crowd.** Wikidata5M is a snapshot of Wikidata from July 2019. `make/fresh.py` draws random item numbers between Q70,000,000 and Q135,000,000, which were
given out later, and keeps every human with a place of birth, an English name and an English name of that place, until there are 2,000. Nobody is left out by hand.
The random start is 2026.

**Players that know nobody.** Always the most common answer; the neighbour in a dictionary; the neighbour in a rhyming dictionary; the vote of the 50 most similar names
(these four were made without the guesser); the best guess of the guesser.

**What must come out:**

1. *The chance level is right.* For each of the five players, the number of right answers is one that pure luck gives: exact two-sided test, not below 0.01.
   All five must pass. (If the method is right, one of the five fails by accident in fewer than 5 of 100 such tests.)
2. *Knowledge comes back.* When a player is secretly told the right answer for 10% of the questions, the corrected score is between 8% and 12% for each of the five.
3. *The simple way is worse where it matters.* For the best guess of the guesser, the simple way (one chance level for all questions: the score of the most common answer)
   misses the planted 10% by at least twice as much as the letters do.

If 1 or 2 fails, the claim "what is left is knowledge" is wrong for other crowds. Then this must stand on the first screen of the README, or the method must be changed
and tested on another new crowd. If 3 fails, the letters are not worth the trouble, and the README must say so.

---

**What happened (29 December 2026).** The plan above was committed (`94dee6a`) before the draw. The draw asked for 103,998 item numbers and kept 2,000 people.
All three marks were met (`results/crowd-2026.json`, computed with commit `6c31904`): the five players had p = 0.27, 0.85, 0.86, 0.035 and 0.044; the planted 10% came back as 8.7% to 9.9%;
for the best guess of the guesser the simple way found 16.0% instead of 10%, the letters 8.7%.

Then helpers attacked the project. They found that the test was weaker than it looked:

- Where the letters are sure, they were too sure on this crowd: of the best guesses with a chance of 20% or more, 47 should have been right, and 27 were (p = 0.0002).
  The test over all 2,000 answers did not show this.
- The odds are fitted with the right answers of the other people in the crowd. This is part of the method, but the plan did not say it clearly.
  Without this step the first player fails (p = 0.002).
- The second mark was no separate proof: "10% told" always gives 10% plus nine tenths of what was left before.
- Between 30 and 58 of the 900 people of the exam (it depends on how one counts) had stayed in the learning data, because only the first three spellings of a person were compared.
- The rule for names that give the answer away was not fair to a model that knows much.

# The second final test, also written down before it was run

**What was changed** after the first test:

- The filter in `make/facts.py` looks at all spellings of a person, and the guesser is trained again.
- The fit to the crowd also finds out how telling the names of the crowd are (the number *t* in `luck.py`).
- Whole questions are left out when the letters give the answer away (likeliest answer above 1/2), whatever a model answers. Before, single answers were left out.
- A plain "Rome" in a list of right answers means the place where more people were born. Letters such as "Ǿ" are taken apart.

So the first crowd was used while building, and it proves nothing about the new version. All settings are fixed again: those of `make/train.py`, and in `luck.py` `doubt` = 4 and `spread` = 0.25.

**The second new crowd.** Drawn like the first one, with random start 2027. Nobody from the first crowd is in it.
As before, the odds for each person are fitted with the right answers of the other nine tenths of this crowd, never with their own answer.

**What must come out:**

1. For each of the five players that know nobody: exact two-sided test over all answers not below 0.01.
2. The same test only over the answers with a chance of 20% or more, for the best guess of the guesser: not below 0.01. This is the place where the first version was wrong.
3. When 10% of the answers are told to the best guess of the guesser, 8% to 12% come back, and the simple way (one chance level for everybody) misses the 10% by at least twice as much.

If 1 or 2 fails, this must stand on the first screen of the README, or the method must be changed and tested on another new crowd.
If 3 fails, the README must say that the letters are not worth the trouble. The test is run once.

---

**What happened (29 and 31 December 2026).** This plan was committed (`166ac08`), then the crowd was drawn: 100,000 item numbers, 2,000 people. The counting program was committed
(`27a333e`) before it saw this crowd. It was run once for the result, and all three marks were met (`results/crowd-2027.json`):

1. The five players had p = 0.32, 0.046, 0.53, 0.37 and 0.63.
2. Of the best guesses with a chance of 20% or more, 39.6 should have been right, and 36 were (p = 0.56).
3. Of the 10% that were told, 10.1% came back. The simple way found 16.6%.

Below a chance of 5% there were 38 right answers where 27 were expected (p = 0.044). That was no mark, but it is a hint that the guesser is a little too careful there.
An attack on the finished project counted all three exams together and made it more than a hint: 100 right, 70 expected. It also found that the models know
people from small places less often, or read names better than the guesser; the method allows for neither. All this is measured in `make/doubts.py` and told in the README. The price and the fit were not changed again.

Later changes: an answer such as "London, Ontario" is wrong when the London in England is meant, and the chance of a text that stands for many places counts as 1/2 at most.
Since then "London, Canada" is wrong too. All three were needed for other data. The count of this crowd was repeated. With the first two it gave the same
file, byte for byte; with the third one one of 9,960 random guesses changed between right and wrong, and no share moved by more than about 0.01 points.

On 1 January 2027 the marking became milder: another spelling that the guesser knows for the right place is right too ("Kiev Ukraine", "Bucarest"). That changed 138 of 596,700 published answers,
and the share for the typical model went from 45% to 44%. The result of this crowd stayed the same to the last digit.
