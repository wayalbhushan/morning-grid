"""Run plays between the referee and the player, and guard the frozen player."""
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from crossword import player
from crossword.llm import Client
from crossword.referee import PERSONAS, Referee

HERE = Path(__file__).resolve().parent
LOCK = HERE.parent / "config" / "player_frozen.json"
# Everything that can change what the player reads, thinks or is told.
FROZEN_FILES = ("player.py", "game.py", "referee.py", "llm.py", "news.py", "days.py")


class PlayerChanged(Exception):
    """The player is not frozen, or is not the one that was frozen."""


def play_counted(puzzle, stories, log, lock=LOCK, ask=None):
    """The only way to play a puzzle that counts: frozen player, usual settings, one play each.

    Every play goes into the log. A puzzle already in the log is never played again;
    its first records are returned, which also lets a crashed run carry on."""
    log, ask, records = Path(log), ask or Client(), []
    for persona in PERSONAS:
        player_hash = check_frozen(lock)
        record = _logged_play(log, _puzzle_key(puzzle), persona)
        if record is None:
            record = play_one(puzzle, persona, stories, ask)
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as file:
                file.write(json.dumps({"puzzle": _puzzle_key(puzzle), "puzzle_id": puzzle["puzzle_id"],
                                       "news_date": puzzle["news_date"], "player_hash": player_hash, "record": record}) + "\n")
        records.append(record)
    return records


def _puzzle_key(puzzle):
    """Names a puzzle by its content, so renaming it does not earn a second play."""
    words = [[word[k] for k in ("id", "answer", "clue", "row", "col")] for word in puzzle["words"]]
    return hashlib.sha256(json.dumps([puzzle["news_date"], words]).encode()).hexdigest()[:16]


def _logged_play(log, key, persona):
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    entries = [json.loads(line) for line in lines]
    return next((e["record"] for e in entries if e["puzzle"] == key and e["record"]["persona"] == persona), None)


def play_puzzle(puzzle, stories, ask, mode=None, replay=0):
    """Each persona plays once. For dev tests and replays; counted plays go through play_counted."""
    referee = Referee(puzzle)
    return [_play(referee, persona, stories, ask, mode, replay) for persona in PERSONAS]


def play_one(puzzle, persona, stories, ask, mode=None, replay=0):
    return _play(Referee(puzzle), persona, stories, ask, mode, replay)


def _play(referee, persona, stories, ask, mode, replay):
    memory = player.remember(persona, stories, ask, mode, replay)
    play, someone = referee.start(persona), player.Player(persona, memory, ask, replay)
    while not play.is_over:
        play.guess(*someone.next_guess(play.view(), play.open_words()))
    return play.record()


def fingerprint():
    """One hash over the player's code, prompts, model and settings."""
    parts = [asdict(player.READER), asdict(player.SOLVER), player.SETTINGS, player.CONFIDENCE, player.FOLLOWS, player.READING, player.PLAYING]
    digest = hashlib.sha256(json.dumps(parts).encode())
    for name in FROZEN_FILES:
        digest.update((HERE / name).read_text(encoding="utf-8").encode())  # text mode, so line endings do not matter
    return digest.hexdigest()


def freeze(lock=LOCK):
    if Path(lock).exists():
        raise PlayerChanged(f"already frozen; delete {lock} by hand if the freeze itself was wrong")
    Path(lock).write_text(json.dumps({"hash": fingerprint(), "reader": asdict(player.READER),
                                      "solver": asdict(player.SOLVER), "settings": player.SETTINGS}, indent=1) + "\n", encoding="utf-8")


def check_frozen(lock=LOCK):
    """Return the player's hash, or stop the run if it is not the frozen one."""
    if not Path(lock).exists():
        raise PlayerChanged("the player has not been frozen yet")
    now = fingerprint()
    if json.loads(Path(lock).read_text(encoding="utf-8"))["hash"] != now:
        raise PlayerChanged("the player is not the one that was frozen")
    return now
