"""Place words on a 9x9 grid, number them, and write the puzzle JSON.

Rows and columns count from 0 in this module. The puzzle JSON counts from 1.
"""
import random
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

SIZE = 9
WORDS = 8
STEP = {"across": (0, 1), "down": (1, 0)}


@dataclass(frozen=True)
class Placement:
    answer: str
    row: int
    col: int
    direction: str

    def cells(self):
        down, right = STEP[self.direction]
        return [(self.row + i * down, self.col + i * right) for i in range(len(self.answer))]


@dataclass(frozen=True)
class Entry:
    """What a puzzle says about one answer."""
    answer: str
    clue: str
    topic: str
    title: str
    url: str
    published_date: str


def generate_layouts(candidates: Iterable[str], wanted: int, rng: random.Random, max_tries: int | None = None):
    """Return up to `wanted` different valid layouts of 8 words each."""
    words = list(dict.fromkeys(candidates))
    for word in words:
        if not re.fullmatch(r"[A-Z]{3,9}", word):
            raise ValueError(f"answer must be 3 to 9 capital letters: {word!r}")
    layouts = {}
    for _ in range(max_tries or wanted * 50):
        if len(layouts) == wanted:
            break
        layout = _try_layout(words, rng)
        if layout and not problems(layout):
            layouts.setdefault(tuple(render(layout)), layout)
    return list(layouts.values())


def _try_layout(words, rng):
    """Start with one word, then keep adding random words that cross what is there."""
    queue = rng.sample(words, len(words))
    if not queue:
        return None
    first = queue.pop()
    direction = rng.choice(["across", "down"])
    start, line = rng.randint(0, SIZE - len(first)), rng.randrange(SIZE)
    row, col = (line, start) if direction == "across" else (start, line)
    placed = [Placement(first, row, col, direction)]
    letters = dict(zip(placed[0].cells(), first))
    for word in queue:
        spot = _random_spot(word, letters, rng)
        if spot:
            placed.append(spot)
            letters.update(zip(spot.cells(), word))
        if len(placed) == WORDS:
            return placed
    return None


def _random_spot(word, letters, rng):
    """A random legal position where the word crosses a letter already placed, or None."""
    options = [(row - i * down, col - i * right, direction)
               for (row, col), letter in letters.items() if letter in word
               for i, own in enumerate(word) if own == letter
               for direction, (down, right) in STEP.items()]
    rng.shuffle(options)
    for row, col, direction in options:
        if _fits(word, row, col, direction, letters):
            return Placement(word, row, col, direction)
    return None


def _fits(word, row, col, direction, letters):
    """True if the word stays on the grid, agrees at crossings and creates no stray run."""
    down, right = STEP[direction]
    end_row, end_col = row + len(word) * down, col + len(word) * right  # the cell just after the word
    if row < 0 or col < 0 or end_row > SIZE or end_col > SIZE:
        return False
    if (row - down, col - right) in letters or (end_row, end_col) in letters:
        return False
    for letter in word:
        there = letters.get((row, col))
        if there is None and ((row + right, col + down) in letters or (row - right, col - down) in letters):
            return False
        if there not in (None, letter):
            return False
        row, col = row + down, col + right
    return True


def render(layout):
    """Draw the grid as 9 strings, with # for an empty cell."""
    letters = {cell: letter for word in layout for cell, letter in zip(word.cells(), word.answer)}
    return ["".join(letters.get((row, col), "#") for col in range(SIZE)) for row in range(SIZE)]


def number_words(layout):
    """Number start cells left to right, top to bottom. Returns {"1A": placement}."""
    starts = sorted({(word.row, word.col) for word in layout})
    numbers = {cell: i for i, cell in enumerate(starts, 1)}
    ordered = sorted(layout, key=lambda word: (word.row, word.col, word.direction))
    return {f"{numbers[word.row, word.col]}{word.direction[0].upper()}": word for word in ordered}


def crossing_counts(layout):
    """How many letters of each answer are shared with another word."""
    uses = Counter(cell for word in layout for cell in word.cells())
    return {word.answer: sum(uses[cell] > 1 for cell in word.cells()) for word in layout}


def problems(layout):
    """Check a finished layout from scratch, without trusting how it was built."""
    letters = {}
    for word in layout:
        for cell, letter in zip(word.cells(), word.answer):
            if not all(0 <= x < SIZE for x in cell):
                return [f"{word.answer} runs outside the grid"]
            if letters.setdefault(cell, letter) != letter:
                return [f"{word.answer} clashes with another letter"]
    found = []
    if len(layout) != WORDS or len({word.answer for word in layout}) != WORDS:
        found.append(f"need {WORDS} different words")
    if _runs(render(layout)) != set(layout):
        found.append("the grid has a stray run of letters")
    if not _connected(set(letters)):
        found.append("the words are not all connected")
    return found


def _runs(rows):
    """Read every run of 2 or more letters off the drawn grid."""
    runs = set()
    for i in range(SIZE):
        column = "".join(row[i] for row in rows)
        runs |= {Placement(m.group(), i, m.start(), "across") for m in re.finditer(r"[A-Z]{2,}", rows[i])}
        runs |= {Placement(m.group(), m.start(), i, "down") for m in re.finditer(r"[A-Z]{2,}", column)}
    return runs


def _connected(cells):
    todo, seen = list(cells)[:1], set()
    while todo:
        row, col = cell = todo.pop()
        if cell in cells and cell not in seen:
            seen.add(cell)
            todo += [(row + 1, col), (row - 1, col), (row, col + 1), (row, col - 1)]
    return seen == cells


def build_puzzle(puzzle_id: str, news_date: str, layout, entries: dict[str, Entry]):
    """Turn a layout and its clues into the puzzle format, with no plays yet."""
    found = problems(layout)
    if found:
        raise ValueError("; ".join(found))
    words = []
    for word_id, word in number_words(layout).items():
        entry = entries[word.answer]
        words.append({
            "id": word_id, "direction": word.direction, "row": word.row + 1, "col": word.col + 1,
            "answer": word.answer, "clue": entry.clue, "topic": entry.topic,
            "source": {"title": entry.title, "url": entry.url, "published_date": entry.published_date}})
    return {"puzzle_id": puzzle_id, "news_date": news_date, "grid": render(layout), "words": words, "plays": []}
