# never-heard-of-you

**Ask an AI model where Giulia Ferrari was born. If it says "Milan" and that is right: did it know her, or did it only read her name?**
Fact tests count both as knowledge. This project measures how much of a score the letters of the names can explain, and takes that part out.

> **Result:** 67 language models answered the same 900 questions "X was born in ...". For the typical model, which gets 6% right, **the letters of the names explain 44% of the score**.
> For the five best models it is 16%. If one looks only at which places are common, and not at the names, it is 5%. For 5 models, luck could be the whole score.
>
> **The 44% is a rough number.** Other questions could have given 36% to 54%. If the models know people from big places better, it is 37%; if they only read names better than my guesser, it is more. [Why](#how-sure-is-the-44)
>
> **Does the method work?** The marks were written down first. Then players who know nobody took an exam about 2,000 new people. The strongest one, the best guess of my own guesser, got 7.8% right, and 0.1% ± 0.7% was left.

![A dark map of the world: made-up names appear one after the other, and the places where their letters point to light up](docs/names.svg)

**Try it** (one file, no installation, no internet): open [`src/never_heard_of_you/page.html`](src/never_heard_of_you/page.html) in a browser and type any name. Or, with [uv](https://docs.astral.sh/uv/):

```
uv run never-heard-of-you guess "Giulia Ferrari"
```

**Biggest limits:** It works for people and birthplaces; for books, asteroids and other things the small guesser misses too much, [see below](#where-it-does-not-work).
The AI answers are the ones that HELM, a public test of language models by Stanford, published in 2023. Models of today were not tested.

## How it works

A school exam with four choices can take lucky guesses out of the score: a wrong answer costs 1/3 point, so blind guessing earns nothing.
An open question has no choices, but the name still makes some answers likely. So here **every single answer gets its own price**:

1. A tiny guesser (2 MB) learned from 832,560 people in Wikidata which letters go with which birthplaces. It sees only groups of two to five letters and whole words that at least
   100 people share. Everybody with a spelling that equals a name in the exam was left out.
2. Its odds are fitted to the exam: famous people come from big cities more often, and in one crowd names tell more than in another. For this the fit sees the right answers of the
   *other* people in the exam, never those of the person itself. Your own exam needs this too, the program does it.
3. For each answer of a model this gives the chance *p* that the answer is right for somebody with such a name. A right answer earns 1 point, a wrong one costs *p / (1 − p)*.
   With *p* = 1/4 that is the old 1/3.
4. Questions where one place has a chance above 1/2 are left out for everybody, because there the name gives the answer away (0 of the 900).

Whoever knows nobody, and reads names no better than the guesser, ends near zero on average, whatever they answer. What is left is what the model knew beyond that.
The hard part is [`luck.py`](src/never_heard_of_you/luck.py): why the price is right, how the odds are fitted, and how much higher the odds would have to be to explain a whole score as luck.

![Bars of the 20 models with the best scores: the part of each score that the letters explain is grey](docs/models.svg)

| Model | right | left without luck | all of it is luck only if the odds are |
|---|---|---|---|
<!-- models -->
| llama-2-70b | 22.9% | 19.1% ± 1.5% | 6.0 times higher |
| llama-65b | 20.8% | 16.6% ± 1.4% | 5.0 times higher |
| gpt-3.5-turbo-0301 | 19.2% | 16.8% ± 1.2% | 8.0 times higher |
| gpt-3.5-turbo-0613 | 16.2% | 13.8% ± 1.1% | 6.6 times higher |
| palmyra-x | 15.5% | 13.1% ± 1.1% | 6.2 times higher |
| falcon-7b | 11.6% | 6.2% ± 1.2% | 2.2 times higher |
| llama-30b | 11.1% | 9.3% ± 1.1% | 6.0 times higher |
<!-- /models -->

The table shows the five best models and one pair: llama-30b and falcon-7b have nearly the same score, 11.1% and 11.6%, and keep 9.3% and 6.2% when the luck is gone.
So large a gap is rare, and partly chance: it is the most different of 75 such pairs; the typical pair differs by only 0.3 points. ± is the standard error over the questions.
The last column: so many times higher than the guesser thinks the odds of the model's answers would have to be. All 67 models are on the page and in [`results/helm.json`](results/helm.json).

**The ranking hardly changes.** HELM did not ask all models in the same way (one answer, five, or fifteen for each question; 12 models gave five copies of one answer). Among the 755 pairs that were asked
in the same way, 33 change places, and in none of them both differences are larger than 1.96 standard errors. So the correction changes what a score *means*, not who wins.

"Right" is the average over the single answers of a model to the open questions. HELM itself reports other numbers: it counts a question as right if one of several answers is right.

## Does it take away the right amount?

The 900 questions were also used while the method was built, so they prove little about it. A [first final test](PLAN.md) met its marks, but AI helpers that were told to look for faults found that the guesser was too sure where
it was sure. So the method was repaired, new marks were written down, and a second crowd was drawn: 2,000 people with random item numbers in today's Wikidata, which were given out after the data that the guesser learned from.
Players who know nobody took that exam, once (1,992 people count, for the others the name gives the answer away). The first four were made without the guesser, but they are right so seldom
that they test little. The last one is the hard test.

| Player on the new crowd | right | left | right by pure luck?* |
|---|---|---|---|
<!-- crowd -->
| always the most common answer | 0.4% | -0.2% ± 0.1% | p = 0.32 |
| neighbour in a dictionary | 1.1% | 0.5% ± 0.2% | p = 0.05 |
| neighbour in a rhyming dictionary | 0.7% | -0.2% ± 0.2% | p = 0.53 |
| vote of the 50 most similar names | 2.8% | 0.4% ± 0.4% | p = 0.37 |
| best guess of our guesser | 7.8% | 0.1% ± 0.7% | p = 0.63 |
<!-- /crowd -->

\* Exact test: how often does pure luck give a number at least as strange. The mark was "not below 0.01".

The second mark was about the chances: of the best guesses with a chance of 20% or more, 40 should have been right, and 36 were ([table](docs/details.md)).

Third mark: when this player is secretly told 10% of the answers, 8% to 12% must come back. The letters find 10.1%. A simple correction with one chance level for all questions
(how often the most common answer is right) finds 16.6%. **All three marks are met.**

## How sure is the 44%?

AI helpers that were told to look for faults in the finished project raised these doubts. [`make/doubts.py`](make/doubts.py) measures them. That was after the final tests, so there were no marks for it in advance.

| Luck in the score of the typical model | | with other questions (95% of random draws) |
|---|---|---|
| the method, as tested above | 44% | 36% to 54% |
| if the models know people from big places better | 37% | 30% to 50% |
| if the chances at both ends are repaired | 47% | |
| both together | 39% | |

This is the middle of 67 shares, one for each model. It also depends on how HELM asked: 36% for the 23 models with one answer for each question, 50% for the 30 with fifteen.

The price is right only if knowing a person does not depend on the place, and that does not look true: models get almost nobody from small places right. There are two explanations.
If they know people from big places better, the luck is less than 44%. If they only read names better than my guesser, it is more. These answers cannot tell which one is right.
[The details](docs/details.md) show how both were tested.

So the letters explain a large part of a weak score and a small part of a good one. Do not read more out of the 44% than that.

## Where it does not work

The same test with seven other kinds of facts (who wrote X, who discovered X ...) failed for five of them. Names of books or asteroids, for example, come in series, and the small guesser does not see that
([table](docs/details.md)). So use it for people and birthplaces only. More limits:

- The guesser finds the luck that *it* can see. A better reader of names would find more, and then less would be left.
- If very many of your people come from the biggest places, some luck stays in. In made-up exams where the 50 most common places were three times as common as usual, a player who knew nobody got 14.5% right and kept 3.3%.
- 27% of the right places in the 900 questions, and 34% in the new crowd, are not in its list of 5,514 places. A model that guesses such a place right gets the full point.
- It guesses from statistics about names. Do not use it to judge a person. This project writes about models, never about single people of the data.

## Your own model

Ask it where people were born and write a table (CSV in UTF-8) with the columns `name`, `answer` and `right` (several spellings with `|` between them). Write only the place as the answer. The program also finds it in usual sentences such as "She was born in Milan in 1950.",
and it tells you which answers it could not read. It knows many spellings ("NYC", "Kiev"), but the more of them stand in `right`, the better. Then:

```
uv run never-heard-of-you score examples/answers.csv
```

[`examples/answers.csv`](examples/answers.csv) shows the form with made-up people. Take at least 200 people: with fewer the result is very rough, and the program says so.

## What is new here

That names give answers away is known, and so is the price for a wrong guess. Also telling from the letters of a name where somebody comes from is
[an old task](https://arxiv.org/abs/1708.07903). What I did not find elsewhere is the combination: a guesser from outside that sees only letters, a chance for every single open answer, and a
corrected score for answers that were published long ago. Three searches by AI helpers (about 75 queries, 29 December 2026) found no work that does this. That is no proof.

| Close work | What it does | What is different here |
|---|---|---|
| [LAMA-UHN](https://arxiv.org/abs/1911.03681) (2019) | deletes questions that a name gives away, by a yes/no rule | nearly every question stays, and each answer gets its own price |
| [Factual Probing Is \[MASK\]](https://arxiv.org/abs/2104.05240) (2021) | trains guessers that see only the name, splits a test into easy and hard facts | a chance for each answer, and one corrected score |
| [Knowledgeable or Educated Guess?](https://arxiv.org/abs/2106.09231) (2021) | shows that older models often answer from the wording of the question, not from knowledge | looks at the name, not at the wording, and corrects the score |
| [KaRR](https://arxiv.org/abs/2305.10519) (2023) | a chance level for each fact, taken from the tested model | the chance comes from outside, so published answers are enough |
| [PrISM](https://arxiv.org/abs/2410.14405) (2024) | sorts answers into recall, rule of thumb and guess, to look inside models | no look inside, but a score |
| [WikiMem](https://arxiv.org/abs/2507.11128) (2025) | compares a name with scrambled look-alikes, inside the tested model | no access to the model is needed |

The price itself is the old school rule. Fair bets on earthquake forecasts give [each forecast its own chance](https://arxiv.org/abs/1005.5041), and
[Why Language Models Hallucinate](https://arxiv.org/abs/2509.04664) proposes a penalty of the same form, but with a limit that the examiner chooses.

## Count it again

Everything can be done again without an account: about 400 MB of downloads, 45 minutes, 6 GB of memory. A graphics card helps, but it is not needed.
Run these lines one after the other, in any shell:

```
uv run python make/download.py work
uv run python make/helm.py work
uv run python make/facts.py work
uv run python make/places.py work
uv run --with torch python make/train.py work
uv run python make/count.py work helm
uv run python make/fresh.py work 2026
uv run python make/fresh.py work 2027
uv run python make/count.py work crowd-2027
uv run python make/count.py work others
uv run python make/doubts.py work
uv run python make/page.py work
uv run python make/readme.py
uv run python make/pictures.py
uv run pytest
```

They download the data, cut out who was born where, train the guesser, count, and build the page, the tables and the pictures. Each file says at its top what it does.
Two things will not come out exactly the same: training on another computer gives slightly other numbers, and Wikidata changes every day, so a new crowd is not the crowd of 29 December 2026.

Tests: `uv run pytest`. They check the correction in made-up worlds where the truth is known, and they compare the page (JavaScript) with the package (Python) for difficult names
(this one needs Node.js, otherwise it is skipped). Tested on Windows 11 with Python 3.12. GitHub runs the tests on Windows and Linux with Python 3.11 and 3.14, and all pass.

## Honest notes

- The code, the tests and this text were written by an AI model (Claude Opus 5.6) in Claude Code.
- Data: the facts come from [Wikidata5M](https://doi.org/10.5281/zenodo.5546383) (CC BY 4.0). The names come from its alias file, which is not in that record: it is taken from
  [a public copy](https://huggingface.co/datasets/intfloat/wikidata5m) that states no licence. Its content are names from Wikidata, whose data are CC0. Neither file is in this repository,
  only statistics about groups of letters. Names and positions of places come from Wikidata itself (CC0), the map from [Natural Earth](https://www.naturalearthdata.com) (public domain).
- HELM's files say nothing about a licence for the answers of the models. So only counts are here, and `make/helm.py` downloads the answers.
- No name of a person from the data is in this repository (only the authors of data and papers are named). The names on the page and in the examples are made up.

MIT licence.
