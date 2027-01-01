# The details

What the [README](../README.md) leaves out. The numbers come from `results/`, and the tests compare them.

## Who knows the people from small places?

The price is right only if knowing a person does not depend on the place. That does not look true. When the right place is so small that the guesser does not have it, the typical model gets 0.3% right;
over all questions it keeps 3.8%. There are two explanations, and these answers cannot tell which one is right:

- The models know people from big places better. Then the method takes too much away, and a second way, which finds out how well a model knows five groups of places, gives 37%. For the best model it leaves 20.3% instead of 19.1%.
  A test with a player who knows half of the people from the 100 most common places and 10% of the others, together 16.8%: the method finds 14.6%, the second way 16.7%.
  (If a player knows the people from small places better, the method finds too much: 45.6% instead of 43.1%.)
- The models read names better than my guesser. Then the method takes too little away, and the luck is more than 44%. A player who knows nobody leaves the same traces if the guesser is worse than the player:
  judged without the letters, it keeps 7.3%, the second way gives it 7.4%, and it seems to know 37% of the people from the 20 most common places, but only 0.3% of those from places after the first 500.

## Are the chances right?

Is a chance of 20% really right in 20 of 100 cases? The best guesses of the guesser on the second new crowd, sorted by their chance. The mark was "not below 0.01" in the last row:

| chance | answers | right answers expected | right | pure luck? |
|---|---|---|---|---|
<!-- levels -->
| 0% to 5% | 969 | 27 | 38 | p = 0.04 |
| 5% to 20% | 887 | 83 | 81 | p = 0.89 |
| 20% to 50% | 136 | 40 | 36 | p = 0.56 |
<!-- /levels -->

All three exams together: below a chance of 5%, 100 best guesses were right where 70 were expected (p = 0.0007); from 20% on, 74 where 91 were expected (p = 0.04).
On the first new crowd alone the repaired guesser would still miss the second mark: 22 right, 35 expected (p = 0.007).

"All three exams" are the 900 questions, the first new crowd and the second one. [`make/doubts.py`](../make/doubts.py) measures this and the part above.

## Other kinds of facts

The same test with seven other kinds of facts, made from things that were set aside in training. Names of books, asteroids and events come in series, and a neighbour in the
dictionary often has the same answer. The small guesser does not see that, so it finds too little luck there. For offices it finds too much. For each kind the table shows the player
whose score is the hardest to explain.

| Question | a player who knows nothing gets right | the guesser expects | can that be? |
|---|---|---|---|
<!-- others -->
| Which currency does X have? | 8.7% (neighbour in a dictionary) | 2.2% | no |
| Who discovered X? | 9.7% (neighbour in a dictionary) | 6.4% | no |
| What kind of thing is X? | 15.2% (neighbour in a rhyming dictionary) | 10.4% | yes |
| Which illness does X treat? | 4.3% (neighbour in a rhyming dictionary) | 1.6% | yes |
| What is X part of? | 8.9% (neighbour in a dictionary) | 2.7% | no |
| Which office did X hold? | 11.8% (always the most common answer) | 16.4% | no |
| Who wrote X? | 3.7% (vote of the 50 most similar names) | 0.4% | no |
<!-- /others -->

"Yes" means: pure luck gives such a number in at least 1 of 100 cases. Three rows say little: only 93 questions about illnesses, 104 about currencies and 224 about kinds of things
were open (no answer with a chance above 1/2).

## More limits

- A model that knows only "this is a tennis player from the 1990s" also beats the letters. That counts as knowledge here.
- Some published answers look as if they were drawn with a stuck random number: for 6 models the most common first letter is K, for Pythia 6.9B in 69% of the answers.
  The two Pythia models are among the 5 whose whole score could be luck.
- "Milan" is right for a list with "Milan, Italy" and the other way round. But "London, Ontario" and "London, Canada" are wrong when the one in England is meant. If the guesser does not know the other place ("London, Kentucky"), the answer counts as right.
- The guesser is not a list of people, but it is not fully blind for them either: for 20,000 people that it learned from, its first guess is right for 8.8%, for 20,000 others for 7.4%.
