"""Clue checks the creator may use. Kept apart from validate.py, which loads the referee."""
import re


def clue_reveals_answer(clue, answer):
    """True if the answer is spelled out in the clue once spaces and punctuation go."""
    return answer.lower() in re.sub(r"[^a-z]", "", clue.lower())
