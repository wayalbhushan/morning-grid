import inspect
import json

import pytest

from crossword import game, player
from crossword.game import PlayerChanged
from crossword.referee import MISS_LIMIT, PERSONAS, Referee


def story(n, topic, outlets=2):
    return {"id": str(n), "title": f"{topic} headline {n}", "url": f"https://example.com/{n}", "outlet": "Paper",
            "published": "2026-12-10T10:00:00+05:30", "topic": topic, "outlets": outlets, "body": f"{topic} body text {n}"}


STORIES = [story(i * 100 + n, topic, 60 - n) for i, topic in enumerate(["sports", "entertainment", "current_affairs"])
           for n in range(40)]


class FakeModel:
    """Writes empty notes, then answers from a list of {id: (answer, confidence)}."""

    def __init__(self, *turns):
        self.turns, self.prompts, self.replays = list(turns), [], []

    def __call__(self, model, prompt, system="", replay=0, needs=None):
        self.prompts.append(system + prompt)
        self.replays.append(replay)
        if "notes" in system.lower() and "crossword" not in prompt.lower():
            return {"notes": ["A remembered fact"]}
        turn = self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]
        return {"guesses": [{"id": k, "answer": a, "confidence": c} for k, (a, c) in turn.items()]}

    def puzzle_prompts(self):
        return [p for p in self.prompts if "crossword" in p.lower() and "pattern" in p.lower()]


ANSWERS = {"1D": "TRAILER", "2D": "WICKET", "3A": "ALBUM", "4D": "BUDGET", "5D": "MEDAL", "6D": "MERGER", "7A": "ACTOR", "8A": "SINGER"}
SURE = {k: (v, "likely") for k, v in ANSWERS.items()}


@pytest.mark.parametrize("mode", ["notes", "open_book"])
@pytest.mark.parametrize("persona, topic", [("sports_fan", "sports"), ("entertainment_fan", "entertainment"),
                                            ("current_affairs_fan", "current_affairs")])
def test_a_persona_reads_full_articles_on_its_own_topic_only(persona, topic, mode):
    model = FakeModel(SURE)
    text = player.remember(persona, STORIES, model, mode=mode) + "\n".join(model.prompts)
    for s in STORIES:
        assert (s["body"] in text) == (s["topic"] == topic)


def test_headlines_from_other_topics_are_the_most_widely_carried_ones():
    memory = player.remember("sports_fan", STORIES, FakeModel(SURE))
    assert "entertainment headline 100\n" in memory + "\n"
    assert memory.count("entertainment headline") == player.SETTINGS["headlines_remembered"]


def test_open_book_keeps_the_articles_and_notes_mode_does_not():
    assert "sports body text 1" in player.remember("sports_fan", STORIES, FakeModel(SURE), mode="open_book")
    assert "sports body text 1" not in player.remember("sports_fan", STORIES, FakeModel(SURE), mode="notes")


def test_notes_are_written_without_seeing_the_puzzle(sample):
    model = FakeModel(SURE)
    game.play_puzzle(sample, STORIES, model, mode="notes")
    clues = [w["clue"] for w in sample["words"]]
    assert not any(clue in p for p in model.prompts if p not in model.puzzle_prompts() for clue in clues)


def test_no_prompt_holds_an_answer_topic_label_or_source(sample):
    model = FakeModel({k: ("", "none") for k in ANSWERS})
    game.play_puzzle(sample, [], model)
    for prompt in model.puzzle_prompts():
        for word in sample["words"]:
            assert word["answer"] not in prompt and word["source"]["url"] not in prompt and word["source"]["title"] not in prompt


def test_the_player_functions_never_receive_the_referee_or_puzzle():
    names = {n for f in (player.remember, player.Player.__init__, player.Player.next_guess) for n in inspect.signature(f).parameters}
    assert names <= {"self", "persona", "stories", "ask", "mode", "replay", "memory", "view", "open_words"}


def test_the_player_is_not_told_when_personas_give_up():
    source = inspect.getsource(player)
    assert "MISS_LIMIT" not in source and "crossword.referee" not in [line.split()[1] for line in source.splitlines() if line.startswith("from")]


def test_a_player_that_knows_everything_solves_all_eight(sample):
    plays = game.play_puzzle(sample, STORIES, FakeModel(SURE))
    assert [p["persona"] for p in plays] == list(PERSONAS) and all(p["words_solved"] == 8 for p in plays)


def test_a_player_that_knows_nothing_gives_up_at_its_limit(sample):
    plays = game.play_puzzle(sample, STORIES, FakeModel({k: ("", "none") for k in ANSWERS}))
    assert {p["persona"]: len(p["attempts"]) for p in plays} == MISS_LIMIT
    assert all(p["gave_up"] for p in plays)


def test_the_most_confident_guess_goes_first(sample):
    turn = SURE | {"7A": ("ACTOR", "certain")}
    assert game.play_puzzle(sample, [], FakeModel(turn))[0]["attempts"][0] == {"word": "7A", "guess": "ACTOR"}


@pytest.mark.parametrize("bad", [("ACTED", "none"), ("ACT", "certain"), ("", "certain"), ("AC TORS", "certain"), ("ACTOR", "90"), ("ACTOR", None)])
def test_unsure_or_impossible_answers_become_a_blank(sample, bad):
    play = Referee(sample).start("sports_fan")
    one = player.Player("sports_fan", "", FakeModel({"7A": bad}))
    assert one.next_guess(play.view(), ["7A"]) == ("7A", "")


def test_an_answer_that_clashes_with_known_letters_becomes_a_blank(sample):
    play = Referee(sample).start("sports_fan")
    play.guess("5D", "MEDAL")  # puts A at the start of 7A
    one = player.Player("sports_fan", "", FakeModel({"7A": ("MOTOR", "certain")}))
    assert one.next_guess(play.view(), ["7A"]) == ("7A", "")


def test_the_model_is_asked_again_only_when_new_letters_help(sample):
    # 6D crosses 7A only, so solving 6D changes one open word; three misses in a row change nothing.
    model = FakeModel({"2D": ("BOWLED", "certain"), "4D": ("TARIFF", "likely"), "6D": ("STRIKE", "guess")})
    game.play_one(sample, "sports_fan", [], model)
    assert len(model.puzzle_prompts()) == 1


def test_a_missing_word_in_the_reply_counts_as_no_idea(sample):
    play = Referee(sample).start("sports_fan")
    one = player.Player("sports_fan", "", FakeModel({"zz": ("ACTOR", "certain")}))
    assert one.next_guess(play.view(), ["7A"]) == ("7A", "")


def test_plays_pass_the_strict_validator(sample):
    from crossword.validate import validate
    model = FakeModel(SURE | {"3A": ("", "none"), "8A": ("WRONGS", "certain")})
    assert validate(sample | {"plays": game.play_puzzle(sample, STORIES, model)}) == []


def test_freezing_then_changing_one_character_stops_the_run(tmp_path, monkeypatch):
    lock = tmp_path / "frozen.json"
    game.freeze(lock)
    assert game.check_frozen(lock) == game.fingerprint()
    monkeypatch.setattr(player, "SETTINGS", player.SETTINGS | {"notes_per_call": 31})
    with pytest.raises(PlayerChanged):
        game.check_frozen(lock)


@pytest.mark.parametrize("name", game.FROZEN_FILES)
def test_every_file_that_shapes_the_player_is_in_the_hash(name, tmp_path, monkeypatch):
    import shutil
    before = game.fingerprint()
    copy = tmp_path / "crossword"
    shutil.copytree(game.HERE, copy)
    (copy / name).write_text((copy / name).read_text(encoding="utf-8") + "#", encoding="utf-8")
    monkeypatch.setattr(game, "HERE", copy)
    assert game.fingerprint() != before


def test_changing_who_a_persona_is_changes_the_hash(monkeypatch):
    before = game.fingerprint()
    monkeypatch.setattr(player, "FOLLOWS", player.FOLLOWS | {"sports_fan": ("sports", "a chess fan")})
    assert game.fingerprint() != before


def test_a_frozen_player_cannot_be_frozen_again(tmp_path):
    lock = tmp_path / "frozen.json"
    game.freeze(lock)
    with pytest.raises(PlayerChanged):
        game.freeze(lock)


def test_a_run_without_a_freeze_is_refused(tmp_path):
    with pytest.raises(PlayerChanged):
        game.check_frozen(tmp_path / "missing.json")
    lock = tmp_path / "frozen.json"
    lock.write_text(json.dumps({"hash": "old"}))
    with pytest.raises(PlayerChanged):
        game.check_frozen(lock)


def test_confidence_is_a_word_not_a_number():
    """Asked for a percentage, the model sometimes rated every answer 0, even ones it knew."""
    assert "percent" not in player.PLAYING and all(word in player.PLAYING for word in player.CONFIDENCE)


def test_a_fair_guess_is_played(sample):
    play = Referee(sample).start("sports_fan")
    one = player.Player("sports_fan", "", FakeModel({"7A": ("ACTOR", "Guess")}))
    assert one.next_guess(play.view(), ["7A"]) == ("7A", "ACTOR")


def test_the_player_sees_exactly_this_and_nothing_else(sample):
    """The whole prompt, letter by letter, so any leak shows up here."""
    stories = [story(1, "sports"), story(2, "entertainment"), story(3, "current_affairs")]
    model = FakeModel(SURE)
    game.play_one(sample, "sports_fan", stories, model)
    shape = "\n".join("".join("#" if letter == "#" else "." for letter in row) for row in sample["grid"])
    words = "\n".join(f"{w['id']} {w['direction']}, {len(w['answer'])} letters, pattern {'.' * len(w['answer'])}: {w['clue']}"
                      for w in sample["words"])
    expected = ("What you read in full:\nsports headline 1\nsports body text 1\n\nHeadlines you saw:\n- current_affairs headline 3\n"
                f"- entertainment headline 2\n\nThe crossword grid (# is empty):\n{shape}\n\nWords still to solve:\n{words}")
    assert model.puzzle_prompts()[0] == player.PLAYING.format(who=player.FOLLOWS["sports_fan"][1]) + expected


def test_the_prompts_say_nothing_about_giving_up():
    for hint in ("miss", "give up", "gives up", "stop", "in a row", "3", "4", "6"):
        assert hint not in (player.PLAYING + player.READING).lower()


def test_nothing_is_remembered_from_the_last_puzzle(sample):
    other = sample | {"words": [w | {"clue": f"Other clue {w['id']}"} for w in sample["words"]]}
    after, fresh = FakeModel(SURE), FakeModel(SURE)
    game.play_puzzle(other, [story(9, "sports")], FakeModel(SURE))
    game.play_puzzle(sample, STORIES, after)
    game.play_puzzle(sample, STORIES, fresh)
    assert after.prompts == fresh.prompts and "Other clue" not in "".join(after.prompts)


@pytest.mark.parametrize("mode", ["notes", "open_book"])
def test_a_replay_asks_every_question_afresh(sample, mode):
    model = FakeModel(SURE)
    game.play_one(sample, "sports_fan", STORIES, model, mode, replay=2)
    assert set(model.replays) == {2}


@pytest.fixture
def frozen(tmp_path):
    game.freeze(tmp_path / "frozen.json")
    return dict(log=tmp_path / "plays.jsonl", lock=tmp_path / "frozen.json")


def test_a_counted_puzzle_is_played_once_and_never_again(sample, frozen):
    first = game.play_counted(sample, STORIES, ask=FakeModel(SURE), **frozen)
    second = FakeModel({k: ("", "none") for k in ANSWERS})
    assert game.play_counted(sample | {"puzzle_id": "renamed"}, STORIES, ask=second, **frozen) == first
    assert second.prompts == [] and len(frozen["log"].read_text().splitlines()) == 3


def test_a_crash_between_personas_keeps_the_finished_plays(sample, frozen):
    class Crash(FakeModel):
        def __call__(self, *args, **kwargs):
            if "entertainment fan" in kwargs["system"]:
                raise RuntimeError("network gone")
            return super().__call__(*args, **kwargs)
    with pytest.raises(RuntimeError):
        game.play_counted(sample, STORIES, ask=Crash(SURE), **frozen)
    model = FakeModel(SURE)
    game.play_counted(sample, STORIES, ask=model, **frozen)
    assert not any("a sports fan" in prompt for prompt in model.prompts)


def test_every_counted_play_is_logged_with_the_player_hash(sample, frozen):
    game.play_counted(sample, STORIES, ask=FakeModel(SURE), **frozen)
    assert all(json.loads(line)["player_hash"] == game.fingerprint() for line in frozen["log"].read_text().splitlines())


def test_a_counted_play_stops_if_the_player_changed(sample, frozen, monkeypatch):
    monkeypatch.setattr(player, "SETTINGS", player.SETTINGS | {"headlines_remembered": 5})
    with pytest.raises(PlayerChanged):
        game.play_counted(sample, STORIES, ask=FakeModel(SURE), **frozen)


def test_counted_plays_cannot_choose_a_mode_or_a_replay():
    assert set(inspect.signature(game.play_counted).parameters) == {"puzzle", "stories", "log", "lock", "ask"}


def test_counting_a_puzzle_asks_no_more_than_one_plain_play(sample, frozen):
    """Playing three times and keeping the best would show up as extra questions."""
    counted, plain = FakeModel(SURE), FakeModel(SURE)
    game.play_counted(sample, STORIES, ask=counted, **frozen)
    game.play_puzzle(sample, STORIES, plain)
    assert counted.prompts == plain.prompts and set(counted.replays) == {0}


@pytest.mark.skipif(not game.LOCK.exists(), reason="not frozen yet")
def test_the_committed_player_is_the_frozen_one():
    assert game.check_frozen() == json.loads(game.LOCK.read_text(encoding="utf-8"))["hash"]


@pytest.mark.skipif(not game.LOCK.exists(), reason="not frozen yet")
def test_the_dev_results_came_from_the_frozen_player():
    report = json.loads((game.HERE.parent / "data" / "player_tests.json").read_text(encoding="utf-8"))
    assert report["player_hash"] == game.check_frozen()
