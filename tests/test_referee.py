import json

import pytest

from crossword.referee import Referee, RuleBroken
from tests.helpers import dummy_puzzle


@pytest.fixture
def referee(sample):
    return Referee(sample)


def miss(play, *words):
    for word in words:
        play.guess(word, "")


def test_says_only_right_or_wrong(referee):
    play = referee.start("sports_fan")
    assert play.guess("2D", "WICKET") is True
    assert play.guess("5D", "MODEL") is False


@pytest.mark.parametrize("persona, limit", [("sports_fan", 3), ("entertainment_fan", 4), ("current_affairs_fan", 6)])
def test_gives_up_after_the_limit_of_misses_in_a_row(referee, persona, limit):
    play = referee.start(persona)
    words = ["1D", "2D", "3A", "4D", "5D", "6D"]
    miss(play, *words[:limit - 1])
    assert not play.is_over
    miss(play, words[limit - 1])
    assert play.is_over and play.record()["gave_up"] is True


def test_a_correct_answer_resets_the_streak(referee):
    play = referee.start("sports_fan")
    miss(play, "1D", "3A")
    play.guess("2D", "WICKET")
    miss(play, "4D", "5D")
    assert not play.is_over


def test_a_miss_on_the_last_word_that_reaches_the_limit_is_giving_up(referee):
    play = referee.start("sports_fan")
    for word, guess in [("2D", "WICKET"), ("5D", "MEDAL"), ("1D", "TRAILER"), ("3A", "ALBUM"), ("7A", "ACTOR")]:
        play.guess(word, guess)
    miss(play, "8A", "4D", "6D")
    assert play.record()["gave_up"] is True and play.record()["words_solved"] == 5


def test_no_guess_is_allowed_after_giving_up(referee):
    play = referee.start("sports_fan")
    miss(play, "1D", "2D", "3A")
    with pytest.raises(RuleBroken):
        play.guess("4D", "BUDGET")


def test_a_missed_word_cannot_be_retried_until_a_new_letter_appears(referee):
    play = referee.start("current_affairs_fan")
    miss(play, "3A")
    with pytest.raises(RuleBroken):
        play.guess("3A", "ALBUM")
    play.guess("6D", "MERGER")  # does not cross 3A
    assert "3A" not in play.open_words()
    play.guess("4D", "BUDGET")  # shares the B of ALBUM
    assert "3A" in play.open_words()
    assert play.guess("3A", "ALBUM") is True


def test_a_solved_word_cannot_be_guessed_again(referee):
    play = referee.start("sports_fan")
    play.guess("2D", "WICKET")
    with pytest.raises(RuleBroken):
        play.guess("2D", "WICKET")


def test_unknown_words_and_personas_are_refused(referee):
    with pytest.raises(RuleBroken):
        referee.start("sports_fan").guess("9A", "TAX")
    with pytest.raises(RuleBroken):
        referee.start("film_critic")


def test_each_persona_plays_a_puzzle_once(referee):
    referee.start("sports_fan")
    with pytest.raises(RuleBroken):
        referee.start("sports_fan")


def test_play_ends_without_giving_up_when_nothing_new_can_be_tried(referee):
    play = referee.start("current_affairs_fan")
    for word, guess in [("4D", "BUDGET"), ("6D", "MERGER"), ("2D", "WICKET"), ("5D", "MEDAL"), ("1D", "TRAILER")]:
        play.guess(word, guess)
    miss(play, "3A", "7A", "8A")
    assert play.is_over and play.record()["gave_up"] is False


def test_a_record_is_not_available_while_words_are_untried(referee):
    play = referee.start("sports_fan")
    play.guess("2D", "WICKET")
    with pytest.raises(RuleBroken):
        play.record()


def test_guesses_are_tidied_to_capital_letters(referee):
    play = referee.start("sports_fan")
    assert play.guess("2D", " wicket ") is True
    assert play.attempts == [{"word": "2D", "guess": "WICKET"}]


def test_the_view_has_only_the_allowed_fields(referee):
    view = referee.start("sports_fan").view()
    assert set(view) == {"shape", "words"}
    assert all(set(w) == {"id", "direction", "row", "col", "length", "clue", "pattern"} for w in view["words"])


@pytest.mark.parametrize("seed", range(20))
def test_the_view_hides_answers_topics_and_sources(seed):
    puzzle = dummy_puzzle(seed)
    text = json.dumps(Referee(puzzle).start("sports_fan").view())
    for word in puzzle["words"]:
        assert word["answer"] not in text and word["source"]["url"] not in text and word["source"]["title"] not in text
    assert "topic" not in text and "evidence" not in text


def test_the_view_shows_letters_from_solved_words_only(referee):
    play = referee.start("sports_fan")
    pattern = lambda word: next(w["pattern"] for w in play.view()["words"] if w["id"] == word)
    miss(play, "7A")
    assert pattern("7A") == "....."
    play.guess("5D", "MEDAL")
    assert pattern("7A") == "A...." and pattern("3A") == "....M" and pattern("5D") == "MEDAL"


def test_changing_the_view_cannot_change_the_game(referee):
    play = referee.start("sports_fan")
    play.view()["words"].clear()
    assert len(play.view()["words"]) == 8


def test_the_view_is_exactly_the_empty_grid_and_the_clues(sample, referee):
    """Compared whole, so an extra field, a visible letter or a telling order would fail."""
    assert referee.start("sports_fan").view() == {
        "shape": ["".join("#" if letter == "#" else "." for letter in row) for row in sample["grid"]],
        "words": [{"id": w["id"], "direction": w["direction"], "row": w["row"], "col": w["col"], "length": len(w["answer"]),
                   "clue": w["clue"], "pattern": "." * len(w["answer"])} for w in sample["words"]]}
