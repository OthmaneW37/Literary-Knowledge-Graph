"""Turn the pages of a Wikisource work into one Markdown file with true chapter numbers.

Reading limits rely on these numbers, so two things matter here: a page that
repeats the whole work ("Texte entier") must not become chapter 1, and the page
"Chapitre 12" must be chapter 12. The file format is one "# Chapitre N — name"
heading per chapter; `parse` reads it back, so an already imported book can be
repaired from its raw file without the network.
"""
from __future__ import annotations

import re
import unicodedata

# Bump when `compose` changes what an existing raw file should look like.
LAYOUT_VERSION = 2

Section = tuple[str, str]  # (page name, text); an empty name is front matter

_GENERATED = re.compile(r"(?m)^# Chapitre \d+ — (.*)$")
_WHOLE_TEXT = re.compile(
    r"(?:(?:le |the )?(?:texte|roman|livre|ouvrage|oeuvre|version|edition|text|book|novel|work) )?"
    r"(?:entiere?|integrale?|complete?|en entier|en une (?:seule )?page|sur une (?:seule )?page|entire|full|single page)"
    r"|(?:entire|full|complete|whole) (?:text|book|novel|work)")
# "XII" and "XII. Le bal" are chapter numbers; "M. Noirtier" and "1984" are titles.
_CHAPTER_NAME = re.compile(r"(?:chapitre|chapter|chap\.?)\s+([ivxlcdm]+|\d+|premier)\b|([ivx]+|[clx][ivxlc]+|\d{1,3})(?=\s*(?:$|[.:—–-]))",
                           re.IGNORECASE)
_PART_NAME = re.compile(r"(?:livre|tome|partie|part|book|volume|acte|act)\s+([ivxlcdm]+|\d+|premier|premiere)\b", re.IGNORECASE)
_INNER_CHAPTER = re.compile(r"(?m)^#{2,4} (?:(?:chapitre|chapter)\s+)?([IVXLCDM]+|\d+)\b[^\n]*$", re.IGNORECASE)
_ROMAN = re.compile(r"m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})")
_GRAM = 8


def _plain(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold().replace("œ", "oe"))
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[\W_]+", " ", value).strip()


def _number(value: str) -> int | None:
    value = _plain(value)
    if value in {"premier", "premiere"}:
        return 1
    if value.isdigit():
        return int(value)
    if not value or not _ROMAN.fullmatch(value):
        return None
    digits = [{"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}[char] for char in value]
    return sum(-n if n < max(digits[i:]) else n for i, n in enumerate(digits))


def _page(name: str) -> str:
    return name.rsplit("/", 1)[-1].strip()


def _chapter_number(name: str) -> int | None:
    match = _CHAPTER_NAME.match(_page(name))
    return _number(match[1] or match[2]) if match else None


def _page_number(name: str) -> int | None:
    number = _chapter_number(name)
    if number is None and (match := _PART_NAME.match(_page(name))):
        number = _number(match[1])
    return number


def _grams(text: str) -> list[int]:
    words = re.findall(r"[^\W_]+", re.sub(r"(?m)^#.*$", "", text).casefold())
    return [hash(tuple(words[i:i + _GRAM])) for i in range(max(0, len(words) - _GRAM + 1))]


def drop_repeated_pages(sections: list[Section]) -> list[Section]:
    """Remove pages that only repeat other pages (the whole text, or a whole volume).

    A page is dropped when most of its own words sit in the other pages and it
    contains several of them entirely. The name alone is never enough: when
    "Texte entier" is the only page holding the text, it is the book.
    """
    grams = {index: _grams(text) for index, (_, text) in enumerate(sections)}
    kept = set(grams)
    for index in sorted(grams, key=lambda i: -len(grams[i])):
        own = set(grams[index])
        smaller = [other for other in kept if other != index and grams[other] and len(grams[other]) < len(grams[index])]
        repeated = [other for other in smaller
                    if sum(gram in own for gram in grams[other]) >= 0.8 * len(grams[other])]
        named = bool(_WHOLE_TEXT.fullmatch(_plain(_page(sections[index][0]))))
        if len(repeated) < (1 if named else 2):
            continue
        covered = set().union(*(grams[other] for other in repeated))
        if len(own & covered) >= (0.5 if named else 0.8) * len(own):
            kept.discard(index)
    return [section for index, section in enumerate(sections) if index in kept]


def _split_inner_chapters(name: str, text: str) -> list[Section]:
    """A page holding a whole book ("Livre I") is split at its own numbered headings."""
    if _chapter_number(name) is not None:
        return [(name, text)]
    starts, expected = [], None
    for match in _INNER_CHAPTER.finditer(text):
        number = _number(match[1])
        # "M. Noirtier" also starts with a Roman numeral: only a sequence counts.
        if number is not None and number in ({1, expected} if starts else {1}):
            starts.append(match)
            expected = number + 1
    if len(starts) < 2:
        return [(name, text)]
    bounds = [match.start() for match in starts] + [len(text)]
    pages = [(f"{name}/{re.sub(r'^#+ ', '', match[0]).strip()}", text[bounds[i]:bounds[i + 1]].strip())
             for i, match in enumerate(starts)]
    opening = text[:bounds[0]].strip()
    if opening:
        pages[0] = (pages[0][0], f"{opening}\n\n{pages[0][1]}")
    return pages


def _numbers(names: list[str]) -> list[int]:
    """Chapter number of each page: its own when it has one, else its reading position.

    Numbering that restarts in each volume cannot limit reading: the chapters are
    then counted through the whole work. Unnumbered pages before the first
    numbered one (preface) are front matter, chapter 0.
    """
    own = [_page_number(name) for name in names]
    first = next((i for i, number in enumerate(own) if number is not None), 0)
    numbers = [0] * first
    for number in own[first:]:
        previous = numbers[-1] if numbers else 0
        numbers.append(previous + 1 if number is None else number)
    counted = numbers[first:]
    if any(b <= a for a, b in zip(counted, counted[1:])) or (counted and counted[0] < 1):
        return [0] * first + list(range(1, len(names) - first + 1))
    return numbers


def compose(sections: list[Section]) -> str:
    pages = [page for name, text in drop_repeated_pages([s for s in sections if s[1].strip()])
             for page in ([(name, text)] if not name else _split_inner_chapters(name, text))]
    numbers = _numbers([name for name, _ in pages])
    return "\n\n".join(text.strip() if number == 0 else f"# Chapitre {number} — {name}\n\n{text.strip()}"
                       for number, (name, text) in zip(numbers, pages))


def parse(markdown: str) -> list[Section]:
    headings = list(_GENERATED.finditer(markdown))
    if not headings:
        return [("", markdown.strip())]
    sections = [("", markdown[:headings[0].start()].strip())]
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(markdown)
        sections.append((heading[1].strip(), markdown[heading.end():end].strip()))
    return [section for section in sections if section[1]]
