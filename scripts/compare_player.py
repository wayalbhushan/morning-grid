"""Compare versions of the player on the dev puzzles. Used once, before the freeze.
Usage: python scripts/compare_player.py [variant ...]   Finished calls are cached, so it can be rerun."""
import json, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from crossword import game
from crossword.llm import Client
from crossword.news import load_day
from crossword.referee import PERSONAS

# name: (mode, replay number)
VARIANTS = {f"{name}{f' replay {n}' if n else ''}": (mode, n)
            for name, mode in (("notes", "notes"), ("open", "open_book")) for n in range(3)}
CLIENT = Client()


def one(job):
    name, puzzle, persona = job
    mode, replay = VARIANTS[name]
    try:
        record = game.play_one(puzzle, persona, STORIES[puzzle["news_date"]], CLIENT, mode, replay)
    except Exception as error:
        print("FAILED", name, puzzle["puzzle_id"], persona, type(error).__name__, str(error)[:150], flush=True)
        return None
    out = ROOT / "cache/dev/plays" / f"{name}_{puzzle['puzzle_id']}_{persona}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(record | {"player_hash": game.fingerprint()}))
    print(name, puzzle["puzzle_id"][-12:], persona, record["words_solved"], record["gave_up"], flush=True)
    return name, puzzle["puzzle_id"], persona, record


PUZZLES = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "cache/dev").glob("dev-*.json"))]
STORIES = {day: load_day(day, "dev") for day in sorted({p["news_date"] for p in PUZZLES})}
if __name__ == "__main__":
    names = sys.argv[1:] or list(VARIANTS)
    jobs = [(n, p, w) for n in names for p in PUZZLES for w in PERSONAS]
    with ThreadPoolExecutor(10) as pool:
        done = [r for r in pool.map(one, jobs) if r]
    solved = defaultdict(list)
    for name, _, persona, record in done:
        solved[name, persona].append(record["words_solved"])
    print("\nwords solved out of 8, by puzzle")
    for (name, persona), scores in solved.items():
        print(f"{name:22}{persona:22}{scores}  mean {sum(scores)/len(scores):.1f}")
