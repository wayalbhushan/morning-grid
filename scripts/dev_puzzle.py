"""Draft a rough puzzle from one dev day, only for testing the player. This is not the creator.
Usage: python scripts/dev_puzzle.py 2026-12-10 [number of puzzles]"""
import json, random, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from crossword.grid import Entry, build_puzzle, generate_layouts
from crossword.llm import Client, Model
from crossword.news import TOPICS, load_day
from crossword.validate import clue_reveals_answer

WRITER = Model("groq", "openai/gpt-oss-120b", reasoning_effort="low")
PER_TOPIC = 10
SYSTEM = """You write crossword clues from news stories for players in India.
Reply with JSON only: {"words": [{"story": 1, "answer": "WORD", "clue": "..."}]}
Give two different answers per story. Each answer is a single word of 3 to 9 letters that appears in that story:
a surname, team, place, film title or strong ordinary word. Each clue is under 12 words, is true according to the
story, points to only one answer and never contains the answer."""


def draft_words(stories, ask):
    words = {}
    for topic in TOPICS:
        batch = [s for s in stories if s["topic"] == topic][:PER_TOPIC]
        text = "\n\n".join(f"Story {i}: {s['title']}\n{' '.join(s['body'].split()[:110])}" for i, s in enumerate(batch, 1))
        for word in ask(WRITER, text, system=SYSTEM)["words"]:
            answer, number = str(word["answer"]).upper(), int(word["story"])
            if not re.fullmatch("[A-Z]{3,9}", answer) or not 1 <= number <= len(batch):
                continue
            story = batch[number - 1]
            if re.search(rf"\b{answer}\b", (story["title"] + " " + story["body"]).upper()) and not clue_reveals_answer(word["clue"], answer):
                words.setdefault(answer, Entry(answer, word["clue"], topic, story["title"], story["url"], story["published"][:10]))
    return words


def main(day, count):
    words = draft_words(load_day(day, "dev"), Client())
    rng, made = random.Random(day), 0
    for layout in generate_layouts(words, 400, rng):
        entries = [words[p.answer] for p in layout]
        if len({e.url for e in entries}) == 8 and all(sum(e.topic == t for e in entries) >= 2 for t in TOPICS):
            made += 1
            puzzle = build_puzzle(f"dev-{day}-{made}", day, layout, words)
            (ROOT / f"cache/dev/{puzzle['puzzle_id']}.json").write_text(json.dumps(puzzle, indent=1), encoding="utf-8")
            print("\n" + puzzle["puzzle_id"], len(words), "candidate words")
            for w in puzzle["words"]: print(f"  {w['id']:3} {w['answer']:9} {w['topic'][:3]} {w['clue']}")
            if made == count: return


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
