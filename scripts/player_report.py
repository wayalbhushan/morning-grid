"""Summarise the dev plays behind the player choice into data/player_tests.json (scores only)."""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWN = {"sports_fan": "sports", "entertainment_fan": "entertainment", "current_affairs_fan": "current_affairs"}


def main():
    puzzles = {}
    for file in (ROOT / "cache/dev").glob("dev-*.json"):
        puzzle = json.loads(file.read_text(encoding="utf-8"))
        puzzles[puzzle["puzzle_id"]] = {w["id"]: w for w in puzzle["words"]}
    plays = defaultdict(dict)
    for file in sorted((ROOT / "cache/dev/plays").glob("*.json")):
        version, puzzle_id, persona = file.stem.split("_", 2)
        plays[version][puzzle_id, persona] = json.loads(file.read_text())
    report = {}
    for version, records in plays.items():
        scores, tried, solved = defaultdict(dict), defaultdict(int), defaultdict(int)
        for (puzzle_id, persona), record in records.items():
            scores[persona][puzzle_id] = record["words_solved"]
            words = puzzles[puzzle_id]
            right = {a["word"] for a in record["attempts"] if a["guess"] == words[a["word"]]["answer"]}
            for word_id in {a["word"] for a in record["attempts"]}:
                kind = "own topic" if words[word_id]["topic"] == OWN[persona] else "other topics"
                tried[kind] += 1
                solved[kind] += word_id in right
        flat = [r["words_solved"] for r in records.values()]
        report[version] = {
            "plays": len(flat), "mean solved": round(sum(flat) / len(flat), 2),
            "share on 5 or 6": round(sum(s in (5, 6) for s in flat) / len(flat), 2),
            "gave up": sum(r["gave_up"] for r in records.values()),
            "solve rate of words tried": {k: round(solved[k] / tried[k], 2) for k in tried}, "scores": scores}
    for mode in ("notes", "open"):
        names = [v for v in plays if v.split(" replay")[0] == mode]
        spread = [[plays[v][key]["words_solved"] for v in names] for key in plays[mode]]
        side = lambda score: (score > 6) - (score < 5)  # below, inside or above the 5 to 6 band
        report[f"{mode}: same puzzle played {len(names)} times"] = {
            "plays repeated": len(spread),
            "same score every time": sum(len(set(s)) == 1 for s in spread),
            "differ by 1 at most": sum(max(s) - min(s) <= 1 for s in spread),
            "largest difference": max(max(s) - min(s) for s in spread),
            "same side of the band every time": sum(len({side(x) for x in s}) == 1 for s in spread)}
    hashes = {r["player_hash"] for version in plays.values() for r in version.values()}
    assert len(hashes) == 1, "these plays came from different versions of the player"
    report["player_hash"] = hashes.pop()
    (ROOT / "data/player_tests.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


main()
