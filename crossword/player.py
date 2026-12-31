"""One persona who read the news yesterday and now plays the crossword.

This module is frozen before round 1. It receives only news stories and the
referee's stripped view, never the puzzle, its answers or the referee itself.
"""
from crossword.llm import Model

NAME = "nvidia/nemotron-3.5-super-vl-120b-a12b"
READER = Model("nvidia", NAME, thinking=False)
SOLVER = Model("nvidia", NAME, thinking=False, max_tokens=8000)
SETTINGS = {
    "mode": "open_book",         # or "notes"; DECISIONS.md section 11 says why
    "articles_per_call": 10,
    "notes_per_call": 12,
    "headlines_remembered": 20,  # from each topic the persona does not follow
}
CONFIDENCE = ("none", "guess", "likely", "certain")  # "none" is played as a blank
FOLLOWS = {
    "sports_fan": ("sports", "a sports fan in India who follows cricket, football and other sports"),
    "entertainment_fan": ("entertainment", "an entertainment fan in India who follows films, music and celebrities"),
    "current_affairs_fan": ("current_affairs", "a reader in India who follows politics, business and technology"),
}

READING = """You are {who}. You are reading the day's news and writing down what would stick in your memory.
Reply with JSON only: {{"notes": ["...", "..."]}}
Write at most {limit} short notes covering all the articles. Keep the names, places and events a reader would
remember the next day. Leave out what a reader would forget, such as exact figures and minor names."""

PLAYING = """You are {who}. Yesterday you read the news. Now you are solving a crossword about it from memory.
Use what you remember and your general knowledge. Do not pretend to know.
Reply with JSON only: {{"guesses": [{{"id": "<word id>", "answer": "<your best answer>", "confidence": "<level>"}}]}}
Give one entry for every word listed. The confidence level is one of these words:
certain: you clearly remember this from the news. likely: you are fairly sure. guess: it could well be something else.
none: you have no real idea.
Each answer is one word of exactly the given length and must fit the pattern. A dot is an unknown letter."""


def remember(persona, stories, ask, mode=None, replay=0):
    """What the persona still has in mind when the puzzle appears. Written before seeing the puzzle."""
    topic, who = FOLLOWS[persona]
    read = [story for story in stories if story["topic"] == topic]
    if (mode or SETTINGS["mode"]) == "open_book":
        known = [f"{story['title']}\n{story['body']}" for story in read]
    else:
        known = _write_notes(who, read, ask, replay)
    return "What you read in full:\n" + "\n".join(known) + "\n\nHeadlines you saw:\n" + "\n".join(_headlines(stories, topic))


def _write_notes(who, stories, ask, replay):
    size, notes = SETTINGS["articles_per_call"], []
    system = READING.format(who=who, limit=SETTINGS["notes_per_call"])
    for start in range(0, len(stories), size):
        articles = "\n\n".join(f"{s['title']}\n{s['body']}" for s in stories[start:start + size])
        reply = ask(READER, articles, system=system, replay=replay, needs="notes")
        notes += [f"- {note}" for note in reply["notes"][:SETTINGS["notes_per_call"]]]
    return notes


def _headlines(stories, own_topic):
    """The most widely carried headlines from each topic the persona only skims."""
    lines = []
    for topic in sorted({story["topic"] for story in stories} - {own_topic}):
        seen = sorted((s for s in stories if s["topic"] == topic), key=lambda s: (-s["outlets"], s["id"]))
        lines += [f"- {story['title']}" for story in seen[:SETTINGS["headlines_remembered"]]]
    return lines


class Player:
    """Plays one puzzle. Nothing is kept for the next one."""

    def __init__(self, persona, memory, ask, replay=0):
        self._who, self._memory, self._ask, self._replay = FOLLOWS[persona][1], memory, ask, replay
        self._guesses, self._patterns = {}, None

    def next_guess(self, view, open_words):
        """Return (word id, guess), most confident first. An empty guess means no idea."""
        words = {word["id"]: word for word in view["words"]}
        patterns = {word_id: words[word_id]["pattern"] for word_id in open_words}
        if self._patterns is None or any(self._patterns.get(k) != pattern for k, pattern in patterns.items()):
            self._guesses, self._patterns = self._think(view, [words[k] for k in open_words]), patterns
        best = max(open_words, key=lambda word_id: self._guesses[word_id][1])
        answer, confidence = self._guesses[best]
        return best, answer if confidence >= CONFIDENCE.index("guess") else ""

    def _think(self, view, words):
        lines = [f"{w['id']} {w['direction']}, {w['length']} letters, pattern {w['pattern']}: {w['clue']}" for w in words]
        prompt = f"{self._memory}\n\nThe crossword grid (# is empty):\n" + "\n".join(view["shape"]) \
            + "\n\nWords still to solve:\n" + "\n".join(lines)
        reply = self._ask(SOLVER, prompt, system=PLAYING.format(who=self._who), replay=self._replay, needs="guesses")
        given = {str(g.get("id")): g for g in reply["guesses"] if isinstance(g, dict)}
        return {word["id"]: _usable(given.get(word["id"], {}), word["pattern"]) for word in words}


def _usable(guess, pattern):
    """The answer and its confidence as a rank from 0 to 3, or a blank if it cannot fit the word."""
    answer = str(guess.get("answer") or "").strip().upper()
    fits = len(answer) == len(pattern) and answer.isascii() and answer.isalpha() \
        and all(known in (".", letter) for known, letter in zip(pattern, answer))
    level = str(guess.get("confidence")).strip().lower()
    return (answer, CONFIDENCE.index(level)) if fits and level in CONFIDENCE else ("", 0)
