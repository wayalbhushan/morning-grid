"""Check a finished puzzle file more strictly than check_puzzle.py does.

The original checker always runs first, so this can only add rules.
"""
import importlib.util
import re
from collections import Counter
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

from crossword.referee import Referee, RuleBroken

CHECKER = Path(__file__).resolve().parent.parent / "check_puzzle.py"


def validate(puzzle):
    """Return a list of problems. An empty list means the puzzle is good."""
    try:
        errors = _load_checker().check(puzzle)
        return errors or _word_problems(puzzle) + _play_problems(puzzle)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        return [f"bad format: {type(error).__name__}: {error}"]


def clue_reveals_answer(clue, answer):
    """True if the answer is spelled out in the clue once spaces and punctuation go."""
    return answer.lower() in re.sub(r"[^a-z]", "", clue.lower())


@cache
def _load_checker():
    spec = importlib.util.spec_from_file_location("check_puzzle", CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _word_problems(puzzle):
    errors = []
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", puzzle["news_date"]):
        errors.append("news_date must look like 2026-12-30")
    for word in puzzle["words"]:
        if not word["clue"].strip():
            errors.append(f"{word['id']}: empty clue")
        if not word["source"]["title"].strip():
            errors.append(f"{word['id']}: empty source title")
        if not urlparse(word["source"]["url"]).netloc:
            errors.append(f"{word['id']}: source url has no site")
    stories = Counter(word["source"]["url"] for word in puzzle["words"])
    errors += [f"two answers come from {url}" for url, count in stories.items() if count > 1]
    return errors


def _play_problems(puzzle):
    """Replay every attempt through the referee, which knows the real rules."""
    errors, referee = [], Referee(puzzle)
    for saved in puzzle["plays"]:
        play = referee.start(saved["persona"])
        try:
            for attempt in saved["attempts"]:
                play.guess(attempt["word"], attempt["guess"])
            if play.record() != saved:
                errors.append(f"{saved['persona']}: the record does not match a replay")
        except RuleBroken as error:
            errors.append(f"{saved['persona']}: {error}")
    return errors
