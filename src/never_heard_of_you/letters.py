"""From a name to letter groups. The page in the browser follows the same rules, and a test compares both."""
import unicodedata
import zlib

# Letters that Unicode does not take apart. People type them without the stroke, so both ways must give the same groups.
PLAIN = str.maketrans({"ß": "ss", "ł": "l", "ø": "o", "đ": "d", "ð": "d", "æ": "ae", "œ": "oe", "ı": "i", "þ": "th", "ħ": "h"})


def clean(text):
    """Small letters, no accents, single spaces: "Šárka O'Neill-Nagy" becomes "sarka o neill nagy"."""
    if text.isascii():
        letters = text.lower()
    else:
        letters = unicodedata.normalize("NFKD", text.lower().translate(PLAIN)).lower().translate(PLAIN)    # twice, for letters like "Ǿ"
        letters = "".join(c for c in letters if unicodedata.category(c) != "Mn")
    return " ".join("".join(c if _counts(c) else " " for c in letters).split())


def _counts(c):
    # Vowel signs of Indian scripts ("Mc") are no letters for Unicode, but a word must not break at them.
    return c.isalnum() or unicodedata.category(c) == "Mc"


def groups(name):
    """All groups of two to five letters and all whole words of a name, as 32-bit numbers.

    The groups of the last word come a second time with a mark, because a family name says something else than a first name.
    """
    words = clean(name).split()
    last = [_number("$" + g) for g in _of_word(words[-1])] if words else []
    return [_number(g) for word in words for g in _of_word(word)] + last


def _of_word(word):
    framed = f"<{word}>"
    return ["#" + word] + [framed[i:i + n] for n in (2, 3, 4, 5) for i in range(len(framed) - n + 1)]


def _number(group):
    return zlib.crc32(group.encode())
