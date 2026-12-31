import random

import pytest

from crossword.grid import Placement, build_puzzle, crossing_counts, generate_layouts, number_words, problems, render
from tests.helpers import DAY, WORDS, entry

SAMPLE = [Placement("TRAILER", 0, 0, "down"), Placement("WICKET", 0, 6, "down"), Placement("ALBUM", 2, 0, "across"),
          Placement("BUDGET", 2, 2, "down"), Placement("MEDAL", 2, 4, "down"), Placement("MERGER", 3, 8, "down"),
          Placement("ACTOR", 5, 4, "across"), Placement("SINGER", 8, 3, "across")]


def test_renders_the_sample_grid():
    assert render(SAMPLE) == ["T#####W##", "R#####I##", "ALBUM#C##", "I#U#E#K#M", "L#D#D#E#E", "E#G#ACTOR",
                              "R#E#L###G", "##T#####E", "###SINGER"]


def test_numbers_the_sample_like_a_standard_crossword():
    assert {k: w.answer for k, w in number_words(SAMPLE).items()} == {
        "1D": "TRAILER", "2D": "WICKET", "3A": "ALBUM", "4D": "BUDGET", "5D": "MEDAL", "6D": "MERGER",
        "7A": "ACTOR", "8A": "SINGER"}


def test_two_words_starting_in_one_cell_share_a_number():
    words = [Placement("TAX", 0, 0, "across"), Placement("TEN", 0, 0, "down")]
    assert set(number_words(words)) == {"1A", "1D"}


def test_the_sample_has_no_problems():
    assert problems(SAMPLE) == []


def test_side_by_side_words_are_a_problem():
    words = [Placement("TAX", 0, 0, "across"), Placement("BUS", 1, 0, "across")]
    assert any("stray" in p for p in problems(words))


def test_words_touching_end_to_end_are_a_problem():
    words = [Placement("TAX", 0, 0, "across"), Placement("BUS", 0, 3, "across")]
    assert any("stray" in p for p in problems(words))


def test_disconnected_words_are_a_problem():
    words = [Placement("TAX", 0, 0, "across"), Placement("BUS", 5, 0, "across")]
    assert any("connected" in p for p in problems(words))


def test_a_word_running_off_the_grid_is_a_problem():
    assert any("outside" in p for p in problems([Placement("TAX", 0, 7, "across")]))


def test_two_letters_in_one_cell_are_a_problem():
    words = [Placement("TAX", 0, 0, "across"), Placement("BUS", 0, 0, "down")]
    assert any("clash" in p for p in problems(words))


def test_every_generated_layout_is_valid_with_eight_different_words():
    layouts = generate_layouts(WORDS, 200, random.Random(1))
    assert len(layouts) == 200
    for layout in layouts:
        assert problems(layout) == []
        assert len({w.answer for w in layout}) == 8


def test_generated_layouts_are_all_different():
    grids = [tuple(render(x)) for x in generate_layouts(WORDS, 200, random.Random(2))]
    assert len(set(grids)) == 200


def test_the_same_seed_gives_the_same_layouts():
    assert generate_layouts(WORDS, 5, random.Random(3)) == generate_layouts(WORDS, 5, random.Random(3))


def test_words_that_cannot_cross_give_no_layout_instead_of_looping_forever():
    assert generate_layouts(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH"], 1, random.Random(4), max_tries=50) == []


@pytest.mark.parametrize("bad", ["AB", "ABCDEFGHIJ", "T20", "NEW DELHI", "wicket"])
def test_unusable_answers_are_refused(bad):
    with pytest.raises(ValueError):
        generate_layouts(WORDS + [bad], 1, random.Random(5))


def test_counts_crossing_letters_for_each_word():
    counts = crossing_counts(SAMPLE)
    assert counts["ACTOR"] == 3 and counts["SINGER"] == 1


def test_puzzle_json_uses_positions_counted_from_one():
    puzzle = build_puzzle("p", DAY, SAMPLE, {w.answer: entry(w.answer, i) for i, w in enumerate(SAMPLE)})
    actor = next(w for w in puzzle["words"] if w["id"] == "7A")
    assert (actor["row"], actor["col"], actor["answer"]) == (6, 5, "ACTOR")
    assert actor["source"] == {"title": "Story 6", "url": "https://example.com/story-6", "published_date": DAY}


def test_puzzle_words_are_listed_in_clue_order():
    puzzle = build_puzzle("p", DAY, SAMPLE[::-1], {w.answer: entry(w.answer) for w in SAMPLE})
    assert [w["id"] for w in puzzle["words"]] == ["1D", "2D", "3A", "4D", "5D", "6D", "7A", "8A"]


def test_a_layout_with_problems_cannot_become_a_puzzle():
    with pytest.raises(ValueError):
        build_puzzle("p", DAY, SAMPLE[:7], {w.answer: entry(w.answer) for w in SAMPLE})
