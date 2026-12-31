import json

import pytest

from crossword import news
from crossword.days import DayLocked

DAY = "2026-12-10"


def raw(n=1, **changes):
    return {"uri": str(n), "url": f"https://www.example.in/sports/cricket/story-{n}", "title": f"Unique headline number{n} word{n}",
            "body": "India won the match. " * 60, "source": {"title": f"Paper {n}"}, "eventUri": None,
            "dateTime": f"{DAY}T10:05:00Z", "dateTimePub": f"{DAY}T10:00:00Z"} | changes


@pytest.mark.parametrize("path, topic", [
    ("/sports/cricket/india-win/articleshow/1.cms", "sports"),
    ("/news/sports/india-win", "sports"),
    ("/entertainment/hindi/bollywood/news/new-film", "entertainment"),
    ("/news/business/markets/sensex-rises", "current_affairs"),
    ("/technology/tech-news/new-phone", "current_affairs"),
    ("/astrology/horoscope/aries-today", "other"),
    ("/city/pune/sports-day-at-school", "other"),
    ("/wwe/news-title-match", "other"),
    ("/entertainment/videos/clip", "other"),
    ("/sports-minister-speaks", "other"),
])
def test_topic_comes_from_the_section_in_the_url(path, topic):
    assert news.topic_of("https://www.example.in" + path) == topic


@pytest.mark.parametrize("title", ["Four killed in highway crash", "Actor dies at 80", "Man held for murder",
                                   "Teen's suicide shocks town", "Blast near market"])
def test_grim_stories_are_spotted(title):
    assert news.is_grim(title, "")


@pytest.mark.parametrize("title", ["India beat Sri Lanka by six wickets", "Diesel price cut", "Film studio studies script"])
def test_ordinary_stories_are_not_grim(title):
    assert not news.is_grim(title, "")


def test_a_grim_opening_line_counts_too():
    assert news.is_grim("Verdict delivered in Kochi case", "The man was convicted of murder in 2024.")


def test_only_articles_published_that_day_in_india_are_kept():
    late, early = raw(2, dateTimePub=f"{DAY}T18:30:00Z"), raw(3, dateTimePub="2026-12-09T18:29:00Z")
    assert [a["id"] for a in news.clean([raw(1), late, early], DAY)] == ["1"]


def test_an_article_with_no_published_date_is_dropped():
    assert news.clean([raw(1, dateTimePub=None)], DAY) == []


def test_an_article_first_seen_long_before_its_published_date_is_dropped():
    assert news.clean([raw(1, dateTime="2026-12-07T10:00:00Z")], DAY) == []


def test_short_articles_are_dropped():
    assert news.clean([raw(1, body="Too short.")], DAY) == []


def test_articles_about_one_event_become_one_story_counted_by_outlet():
    same = [raw(1, eventUri="e1"), raw(2, eventUri="e1"), raw(3, eventUri="e1", source={"title": "Paper 2"})]
    stories = news.clean(same, DAY)
    assert len(stories) == 1 and stories[0]["outlets"] == 2


def test_nearly_identical_headlines_become_one_story():
    pair = [raw(1, title="India beat Sri Lanka by six wickets in Mumbai"),
            raw(2, title="India beat Sri Lanka by six wickets in Mumbai ODI")]
    assert len(news.clean(pair, DAY)) == 1


def test_different_headlines_stay_apart():
    pair = [raw(1, title="India beat Sri Lanka by six wickets"), raw(2, title="Barcelona sign teenage striker")]
    assert len(news.clean(pair, DAY)) == 2


def test_the_most_widely_carried_stories_are_kept_first(monkeypatch):
    monkeypatch.setattr(news, "STORIES_PER_TOPIC", 1)
    articles = [raw(1), raw(2, eventUri="e"), raw(3, eventUri="e")]
    assert news.clean(articles, DAY)[0]["outlets"] == 2


def test_the_result_does_not_depend_on_input_order():
    articles = [raw(n) for n in range(1, 30)]
    assert news.clean(articles, DAY) == news.clean(articles[::-1], DAY)


class FakeApi:
    """Answers like NewsAPI.ai, with a set number of pages for each search."""

    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def __call__(self, body):
        self.calls.append(body)
        page = body["articlesPage"]
        return {"articles": {"pages": self.pages, "results": [raw(f"{body['categoryUri']}{page}")]}}


def test_fetch_reads_pages_spread_over_the_whole_day(tmp_path):
    api = FakeApi(pages=40)
    news._fetch_raw(DAY, api, tmp_path)
    pages = [c["articlesPage"] for c in api.calls if c["categoryUri"] == "news/Sports" and c["dateStart"] == DAY]
    assert len(pages) == news.MAX_PAGES and pages[0] == 1 and pages[-1] == 40 and pages == sorted(set(pages))


def test_fetching_again_uses_the_cache_and_no_tokens(tmp_path):
    api = FakeApi(pages=2)
    first = news._fetch_raw(DAY, api, tmp_path)
    used = len(api.calls)
    assert news._fetch_raw(DAY, api, tmp_path) == first and len(api.calls) == used


def test_the_key_is_never_written_to_the_cache(tmp_path):
    news._fetch_raw(DAY, FakeApi(pages=1), tmp_path)
    assert all("apiKey" not in f.read_text() for f in tmp_path.rglob("*.json"))


def test_a_locked_day_is_refused_before_any_call(tmp_path):
    api = FakeApi(pages=1)
    with pytest.raises(DayLocked):
        news.load_day("2026-12-14", "learn", api, tmp_path, tmp_path)
    assert api.calls == []


def test_the_public_index_has_no_article_text(tmp_path):
    news.load_day(DAY, "dev", FakeApi(pages=1), tmp_path / "cache", tmp_path / "public")
    index = json.loads((tmp_path / "public" / f"{DAY}.json").read_text(encoding="utf-8"))
    assert index and all(set(a) == {"id", "title", "url", "outlet", "published", "topic", "outlets"} for a in index)


@pytest.mark.parametrize("title", ["Actor mourns father-in-law's demise", "Veteran singer passes away",
                                   "Teacher hurt in car accident"])
def test_loss_and_accidents_count_as_grim(title):
    assert news.is_grim(title, "")


@pytest.mark.parametrize("title, tidy", [
    ("Shami named captain of Bengal- Moneycontrol.com", "Shami named captain of Bengal"),
    ("Diljit records a song for King | Video | News18", "Diljit records a song for King"),
    ("What's new: Spider-Man returns", "What's new: Spider-Man returns"),
    ("War of words | Why it matters", "War of words | Why it matters"),
])
def test_outlet_names_are_trimmed_from_headlines(title, tidy):
    assert news.tidy_title(title) == tidy


def test_an_outlet_named_by_its_web_address_gets_a_plain_name():
    story = news.clean([raw(1, source={"title": "https://www.outlookindia.com/"})], DAY)[0]
    assert story["outlet"] == "outlookindia.com"


@pytest.mark.parametrize("title", ["Live | Australia vs New Zealand, Day 2", "LIVE updates: Parliament session"])
def test_live_pages_are_dropped(title):
    assert news.clean([raw(1, title=title)], DAY) == []


def test_a_headline_that_starts_with_a_word_like_live_is_kept():
    assert news.clean([raw(1, title="Lively Lord's crowd cheers India")], DAY)


@pytest.mark.parametrize("path, kept", [("/sport/2026/Dec/10/story", True), ("/sport/2026/12/10/story", True),
                                        ("/sport/2026/Dec/09/story", False), ("/sport/2026/12/09/story", False),
                                        ("/sport/story", True)])
def test_a_date_in_the_url_must_agree_with_the_day(path, kept):
    assert bool(news.clean([raw(1, url="https://www.example.in" + path)], DAY)) is kept


def test_articles_from_the_next_indian_day_are_never_saved(tmp_path):
    """The API uses UTC dates, so a search for 13 Dec also returns early 14 Dec, which is locked."""
    late = lambda body: {"articles": {"pages": 1, "results": [
        raw("ok"), raw("late") | {"dateTimePub": DAY + "T19:30:00Z", "dateTime": DAY + "T19:30:00Z"}]}}
    assert {a["uri"] for a in news._fetch_raw(DAY, late, tmp_path)} == {"ok"}
    assert not any('"late"' in f.read_text() for f in tmp_path.rglob("*.json"))
