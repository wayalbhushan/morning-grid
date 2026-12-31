import json
import subprocess
import sys
from pathlib import Path

import pytest

from crossword.validate import clue_reveals_answer, validate
from tests.helpers import dummy_puzzle

ROOT = Path(__file__).parent.parent


def play_of(puzzle, persona):
    return next(p for p in puzzle["plays"] if p["persona"] == persona)


def word_of(puzzle, word_id):
    return next(w for w in puzzle["words"] if w["id"] == word_id)


def test_accepts_the_sample(sample):
    assert validate(sample) == []


def edit_word(word_id, **changes):
    return lambda p: word_of(p, word_id).update(changes)


def edit_source(**changes):
    return lambda p: word_of(p, "7A")["source"].update(changes)


def edit_play(who, **changes):
    return lambda p: play_of(p, who).update(changes)


def keep_playing(puzzle):
    play_of(puzzle, "sports_fan")["attempts"].append({"word": "8A", "guess": "SINGER"})


# One broken puzzle for every rule in check_puzzle.py.
CHECKER_RULES = {
    "grid size": lambda p: p["grid"].pop(),
    "row length": lambda p: p["grid"].__setitem__(0, "T#####W#"),
    "grid letters": lambda p: p["grid"].__setitem__(0, "t#####W##"),
    "stray run": lambda p: p["grid"].__setitem__(0, "TA####W##"),
    "word missing": lambda p: p["words"].pop(),
    "repeated id": edit_word("7A", id="8A"),
    "wrong number": edit_word("7A", id="9A"),
    "wrong position": edit_word("7A", row=5),
    "wrong direction": edit_word("7A", direction="down"),
    "wrong answer": edit_word("7A", answer="ACTED"),
    "duplicate answer": edit_word("7A", answer="SINGER"),
    "bad news date": lambda p: p.update(news_date="10 December"),
    "empty puzzle id": lambda p: p.update(puzzle_id=""),
    "unknown topic": edit_word("7A", topic="weather"),
    "clue has answer": edit_word("7A", clue="The star of a factory drama"),
    "bad url": edit_source(url="www.example.com"),
    "wrong published date": edit_source(published_date="2026-12-29"),
    "missing persona": lambda p: p["plays"].pop(),
    "repeated persona": edit_play("sports_fan", persona="entertainment_fan"),
    "unknown word tried": lambda p: play_of(p, "sports_fan")["attempts"][0].update(word="9A"),
    "played after giving up": keep_playing,
    "wrong gave_up": edit_play("sports_fan", gave_up=False),
    "wrong words_solved": edit_play("sports_fan", words_solved=6),
}


@pytest.mark.parametrize("name", CHECKER_RULES)
def test_rejects_everything_the_checker_rejects(sample, name, tmp_path):
    CHECKER_RULES[name](sample)
    assert validate(sample) != []
    assert run_checker([sample], tmp_path).returncode == 1


def test_rejects_disconnected_words_like_the_checker(tmp_path):
    grid = ["TAX######", "#########"] * 4 + ["TAX######"]
    puzzle = dummy_puzzle(1) | {"grid": grid}
    assert any("not all connected" in e for e in validate(puzzle))


def stop_early(puzzle):
    play = play_of(puzzle, "entertainment_fan")
    play["attempts"] = play["attempts"][:6]


def retry_without_new_letter(puzzle):
    attempts = play_of(puzzle, "current_affairs_fan")["attempts"]
    attempts.append({"word": "8A", "guess": ""})


def solve_twice(puzzle):
    play_of(puzzle, "entertainment_fan")["attempts"].insert(1, {"word": "1D", "guess": "TRAILER"})


# Mistakes that check_puzzle.py lets through.
CHECKER_GAPS = {
    "stops early": stop_early,
    "retries with nothing new": retry_without_new_letter,
    "solves a word twice": solve_twice,
    "empty clue": edit_word("7A", clue=" "),
    "empty title": edit_source(title=""),
    "url with no site": edit_source(url="http"),
    "two answers from one story": edit_source(url="https://example.com/news/singer-adds-five-tour-dates-after-sell-out"),
    "lower case guess": lambda p: play_of(p, "sports_fan")["attempts"][5].update(guess="singer"),
}


@pytest.mark.parametrize("name", CHECKER_GAPS)
def test_catches_what_the_checker_misses(sample, name, tmp_path):
    CHECKER_GAPS[name](sample)
    assert run_checker([sample], tmp_path).returncode == 0, "the original checker was expected to pass this"
    assert validate(sample) != []


def test_a_missing_field_is_reported_not_raised(sample):
    del sample["words"][0]["source"]
    assert any("bad format" in e for e in validate(sample))


@pytest.mark.parametrize("clue, revealed", [("Star of a factory drama", True), ("An act, or two", True),
                                            ("Performer making his directing debut", False)])
def test_spots_an_answer_hidden_in_a_clue(clue, revealed):
    assert clue_reveals_answer(clue, "ACTOR") is revealed


def run_checker(puzzles, folder):
    files = []
    for i, puzzle in enumerate(puzzles):
        files.append(folder / f"{i}.json")
        files[-1].write_text(json.dumps(puzzle), encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "check_puzzle.py"), *(f.name for f in files)],
                          cwd=folder, capture_output=True, text=True)


@pytest.mark.parametrize("batch", range(10))
def test_a_thousand_random_puzzles_pass_both_checkers(batch, tmp_path):
    puzzles = [dummy_puzzle(seed) for seed in range(batch * 100, batch * 100 + 100)]
    assert [e for p in puzzles for e in validate(p)] == []
    result = run_checker(puzzles, tmp_path)
    assert result.returncode == 0 and result.stdout.count("PASS") == 100


def test_checking_a_clue_does_not_load_the_give_up_limits():
    """The creator checks its clues, and it must never be able to see the referee."""
    import subprocess, sys
    code = "import sys, crossword.clues, crossword.grid; print([m for m in sys.modules if 'referee' in m or 'player' in m])"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip() == "[]"
