"""Hold the answers, judge guesses and apply the give-up rules.

The player only ever receives `Play.view()` and a right or wrong for each guess.
The creator must never import this module, because the give-up limits live here.
"""
import re

STEP = {"across": (0, 1), "down": (1, 0)}  # own copy: this file is frozen, grid.py is not

MISS_LIMIT = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}
PERSONAS = tuple(MISS_LIMIT)


class RuleBroken(Exception):
    """Someone tried a move the game does not allow."""


class Referee:
    """Runs one puzzle. Each persona may play it once."""

    def __init__(self, puzzle):
        self._puzzle = puzzle
        self._started = set()

    def start(self, persona):
        if persona not in MISS_LIMIT:
            raise RuleBroken(f"unknown persona {persona}")
        if persona in self._started:
            raise RuleBroken(f"{persona} has already played this puzzle")
        self._started.add(persona)
        return Play(self._puzzle, persona)


class Play:
    """One persona's attempt at one puzzle."""

    def __init__(self, puzzle, persona):
        self.persona = persona
        self.attempts = []
        self._shape = [re.sub("[A-Z]", ".", row) for row in puzzle["grid"]]
        self._words = {word["id"]: word for word in puzzle["words"]}
        self._solved = set()
        self._letters = {}
        self._pattern_at_miss = {}
        self._streak = 0

    @property
    def gave_up(self):
        return self._streak >= MISS_LIMIT[self.persona]

    @property
    def is_over(self):
        return self.gave_up or not self.open_words()

    def open_words(self):
        """Unsolved words that are untried, or show a new letter since their last miss."""
        return [word_id for word_id in self._words
                if word_id not in self._solved and self._pattern_at_miss.get(word_id) != self._pattern(word_id)]

    def guess(self, word_id, text):
        """Record a guess and say if it is right. An empty guess is a miss."""
        if word_id not in self._words:
            raise RuleBroken(f"unknown word {word_id}")
        if self.gave_up:
            raise RuleBroken(f"{self.persona} has given up")
        if word_id not in self.open_words():
            raise RuleBroken(f"{word_id} is solved, or shows nothing new since the last try")
        guess = re.sub("[^A-Z]", "", text.upper())
        self.attempts.append({"word": word_id, "guess": guess})
        right = guess == self._words[word_id]["answer"]
        if right:
            self._solved.add(word_id)
            self._letters.update(zip(self._cells(word_id), guess))
            self._streak = 0
        else:
            self._pattern_at_miss[word_id] = self._pattern(word_id)
            self._streak += 1
        return right

    def view(self):
        """Everything the player may see, built fresh each time."""
        words = [{"id": word_id, "direction": word["direction"], "row": word["row"], "col": word["col"],
                  "length": len(word["answer"]), "clue": word["clue"], "pattern": self._pattern(word_id)}
                 for word_id, word in self._words.items()]
        return {"shape": list(self._shape), "words": words}

    def record(self):
        """The finished play, in the puzzle file format."""
        if not self.is_over:
            raise RuleBroken("the play is not finished")
        return {"persona": self.persona, "attempts": [dict(a) for a in self.attempts],
                "gave_up": self.gave_up, "words_solved": len(self._solved)}

    def _cells(self, word_id):
        word = self._words[word_id]
        down, right = STEP[word["direction"]]
        return [(word["row"] + i * down, word["col"] + i * right) for i in range(len(word["answer"]))]

    def _pattern(self, word_id):
        return "".join(self._letters.get(cell, ".") for cell in self._cells(word_id))
