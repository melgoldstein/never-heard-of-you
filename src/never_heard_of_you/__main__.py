"""never-heard-of-you                         open the page: type a name and see the guess on a map
never-heard-of-you guess "Giulia Ferrari"  the same in the terminal
never-heard-of-you score answers.csv       take the luck out of the score of your own model (question: where was this person born?)

answers.csv (UTF-8) needs the columns name, answer and right; `right` holds the accepted places with | between them.
An answer is best only a place ("Milan" or "Milan, Italy"). I also find the place in usual sentences ("She was born in Milan in 1950."). An empty answer counts as wrong.
Several answers about one person count together as one question.
"""
import csv
import io
import math
import pathlib
import re
import sys
import webbrowser

from .exam import Exam
from .guesser import HERE, Birthplaces
from .letters import clean
from .luck import correct


FEW = 200   # with fewer people the result is very rough: the standard error alone is then about 2 points


def guess(name):
    guesser = Birthplaces()
    if not guesser.reads(name):
        sys.exit(f"I can read nothing in {name!r}: no group of its letters was common enough in my data. Names in Latin letters work best.")
    print(f"I have never heard of {name}. By the letters alone:")
    for place, odds in guesser.best(name):
        print(f"  {odds:6.1%}  {'#' * round(odds * 100)} {place}")


def read(path):
    """The rows of the table: [(name, answer, accepted places)]. Everything that is wrong with the file is said in one sentence."""
    data = pathlib.Path(path).read_bytes()
    if data[:2] in (b"PK", b"\xd0\xcf"):
        sys.exit(f"{path} is an Excel workbook. In Excel, save it as \"CSV UTF-8\".")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        sys.exit(f"{path} is not in UTF-8. In Excel, save it as \"CSV UTF-8\".")
    csv.field_size_limit(2**31 - 1)
    start = re.match(r"\s*(sep=.\s*)?", text).end()                                   # empty lines, and a line that Excel sometimes writes
    titles, skipped, best = ("name", "answer", "right"), text[:start].count("\n"), []
    for sign in ",;\t":                                                               # Excel writes ; in many countries
        reader = csv.reader(io.StringIO(text[start:], newline=""), delimiter=sign)
        found = [title.strip().lower() for title in next(reader, [])]
        if not best or len(set(titles) & set(found)) > len(set(titles) & set(best)):
            best, comma = found, sign
    table = csv.reader(io.StringIO(text[start:], newline=""), delimiter=comma, strict=True)
    head, missing = best, [title for title in titles if title not in best]
    if missing:
        sys.exit(f"{path} has no column {' and no column '.join(missing)}")
    if double := [title for title in titles if head.count(title) > 1]:
        sys.exit(f"{path} has more than one column {double[0]}")
    rows, line = [], 0
    while True:
        try:
            cells = next(table)
        except StopIteration:
            return rows
        except csv.Error:
            sys.exit(f"{path}, line {line + skipped + 1}: a quotation mark is not closed, or stands in the middle of a cell")
        line, first = table.line_num, not line
        if first:
            continue                                                                 # the titles
        if not any(cell.strip() for cell in cells):
            continue
        if any(cell.strip() for cell in cells[len(head):]):
            sys.exit(f"{path}, line {table.line_num + skipped}: there are more cells than columns. A place with a comma needs quotes: \"Milan, Italy\"")
        row = dict(zip(head, [cell.strip() for cell in cells] + [""] * len(head)))
        accepted = frozenset(place.strip() for place in row["right"].split("|") if clean(place))
        if not row["name"] or not accepted:
            sys.exit(f"{path}, line {table.line_num + skipped}: there is no {'right place' if row['name'] else 'name'}")
        if "|" not in row["right"] and re.search(r"[;/\[\]]", row["right"]):
            sys.exit(f"{path}, line {table.line_num + skipped}: put | between several right places: Milan|Milano")
        rows.append((row["name"], place_in(row["answer"]), accepted))


DATE = r"(?:the )?(?:\d|(?:early|late|January|February|March|April|May|June|July|August|September|October|November|December)\b)"
BEFORE = (r"(?<!\bnot )(?<!n't )\bborn\b(?:(?!\n|[.!?]\s+(?-i:[A-Z])).)*?\b(?:in|at|near)\s+(?!" + DATE + r")(?:the (?:[\w-]+ ){0,3}?(?:city|town|village|capital|municipality) of\s+|an? (?:[\w-]+ ){1,4}?(?:near|in|of)\s+)?",
          r"\b(?:birthplace|place of birth)\b[^.:]*?(?:\bis|\bwas|:)\s+", r"^(?:(?:the )?answer(?: is\b|\s*:)|born\s*:)\s*", r"\b(?:is|was|comes|came) from\s+",
          r"^(?:(?:it is|it's|it was|i think|in|probably|most likely|likely|maybe|perhaps)\s+)+")
AFTER = re.compile(r"(?<!\bSt)(?<!\bMt)(?<!\bFt)[.!?;](?:\s|$)|[\n)]|,?\s+(?:in|on|around|about)\s+" + DATE + r"|,?\s+(?:and|but|where|to)\s+(?=[a-z])")     # "in 1950", "and grew up in Rome"


def place_in(answer):
    """"Giulia Ferrari was born in Milan, Italy. She ..." means "Milan, Italy". A short answer stays as it is."""
    answer = answer.replace("*", "").replace("’", "'").strip()
    for words in BEFORE:
        if found := re.search(words + "(.+)", answer, re.S | re.I):
            return AFTER.split(found[1])[0].strip()
    return AFTER.split(answer)[0].strip()


def score(path):
    rows = read(path)
    number = {person: i for i, person in enumerate(dict.fromkeys((name, accepted) for name, _, accepted in rows))}   # two people may have the same name
    if len(number) < 2:
        sys.exit("I need answers about at least two people.")
    guesser = Birthplaces()
    exam = Exam(guesser, guesser.spellings, list(number), guesser.countries)
    try:
        result = correct(*exam.mark([(number[name, accepted], answer) for name, answer, accepted in rows]))
    except ValueError:
        sys.exit("For fewer than two of these people the birthplace is open: the names of the others give it away.")
    print(f"{len(rows)} answers about {len(number)} people")
    if result.questions < len(number):
        print(f"{len(number) - result.questions} of them are left out, because their names give the birthplace away.")
    print(f"  {result.score:6.1%}  right, {'as usually reported' if result.questions == len(number) else 'among the others'}")
    print(f"  {result.known:6.1%}  left without luck (standard error {result.error:.1%})")
    if math.isfinite(result.times) and result.times > 0:
        print(f"To explain the whole score as luck, the odds of these answers would have to be {result.times:.1f} times higher than this guesser thinks "
              f"(with 95% certainty at least {result.sure:.1f} times).")
    if len(number) < FEW:
        print(f"Careful: {len(number)} people are few. Below {FEW} the result is very rough, and the guesser cannot learn from which places your people usually come.")
    if unknown := sum(not truth for truth in exam.truths):
        print(f"For {unknown} people the right place is not among the {len(guesser.places):,} places of the guesser. There it sees no luck at all.")
    if strange := sum(not guesser.reads(name) for name, _ in number):
        print(f"For {strange} names the guesser can read nothing (other scripts, very rare letters). It only knows which places are common.")
    if strange := [answer for name, answer, accepted in rows if answer and not exam.meaning(answer) and not exam.mark([(number[name, accepted], answer)])[0].any()]:
        print(f"{len(strange)} answers are no place that I know, and count as wrong: {'; '.join(answer[:40] for answer in list(dict.fromkeys(strange))[:3])} ... If there are places in them, write only the place.")


def main(words=None):
    words = sys.argv[1:] if words is None else words
    sys.stdout.reconfigure(encoding="utf-8")   # else Windows cannot print "Gdańsk" into a file or a pipe
    if words and (words[0] == "help" or {"-h", "--help"} & set(words)):
        print(__doc__)
    elif not words:
        page = HERE / "page.html"
        print(f"The page is {page}")
        webbrowser.open(page.as_uri())
    elif words[0] == "guess" and len(words) > 1:
        guess(" ".join(words[1:]))
    elif words[0] == "score" and len(words) == 2:
        if not pathlib.Path(words[1]).is_file():
            sys.exit(f"There is no file {words[1]}")
        score(words[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
