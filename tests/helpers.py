"""Dummy words and a dummy player, so Phase 1 needs no news and no LLM."""
import random

from crossword.grid import Entry, build_puzzle, generate_layouts
from crossword.referee import PERSONAS, Referee

WORDS = """WICKET MEDAL TRAILER ALBUM BUDGET MERGER ACTOR SINGER STADIUM CAPTAIN BOWLER CENTURY STRIKER LEAGUE
TROPHY UMPIRE RACKET SPRINT CINEMA DIRECTOR SEQUEL LYRICS CONCERT DRAMA AWARD CASTING STUDIO TICKET PARLIAMENT
MINISTER RUPEE TARIFF EXPORT STARTUP ELECTION TREATY SATELLITE ROCKET CHIP LOAN BANK COURT PETROL MONSOON
METRO VISA GOAL FILM SONG TAX""".split()
WORDS = [word for word in WORDS if len(word) <= 9]
DAY = "2026-12-10"


def entry(answer, number=0):
    return Entry(answer, f"Dummy hint number {number}", ("sports", "entertainment", "current_affairs", "other")[number % 4],
                 f"Story {number}", f"https://example.com/story-{number}", DAY)


def dummy_play(referee, persona, answers, rng, skill):
    """Guess at random until the referee says there is nothing left to do."""
    play = referee.start(persona)
    while not play.is_over:
        word = rng.choice(play.open_words())
        right = rng.random() < skill
        play.guess(word, answers[word] if right else rng.choice(["", "ZZZ"]))
    return play.record()


def dummy_puzzle(seed):
    rng = random.Random(seed)
    layout = generate_layouts(WORDS, 1, rng)[0]
    entries = {word.answer: entry(word.answer, i) for i, word in enumerate(layout)}
    puzzle = build_puzzle(f"dummy-{seed}", DAY, layout, entries)
    referee = Referee(puzzle)
    answers = {word["id"]: word["answer"] for word in puzzle["words"]}
    puzzle["plays"] = [dummy_play(referee, persona, answers, rng, rng.random()) for persona in PERSONAS]
    return puzzle
