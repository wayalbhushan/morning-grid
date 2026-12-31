"""Turn one Indian calendar day into a short, clean list of news stories.

Order of work: fetch and cache raw articles, drop bad ones, sort by topic,
merge articles about the same event, keep the most widely carried stories.
"""
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from crossword.days import check_day, ist_day, ist_time

ROOT = Path(__file__).resolve().parent.parent
API = "https://eventregistry.org/api/v1/article/getArticles"
CATEGORIES = ("news/Sports", "news/Arts_and_Entertainment", "news/Business", "news/Politics", "news/Technology")
OUTLETS = (
    "timesofindia.indiatimes.com", "economictimes.indiatimes.com", "indiatoday.in", "news18.com", "dnaindia.com",
    "firstpost.com", "deccanherald.com", "moneycontrol.com", "business-standard.com", "newindianexpress.com",
    "deccanchronicle.com", "telegraphindia.com", "tribuneindia.com", "zeenews.india.com", "freepressjournal.in",
    "bollywoodhungama.com", "pinkvilla.com", "sportskeeda.com", "mid-day.com", "outlookindia.com")
MAX_PAGES = 8  # for each category; one page is up to 100 articles and costs one token
MIN_BODY = 800
MAX_DATE_GAP_HOURS = 24
STORIES_PER_TOPIC = 40
SAME_HEADLINE = 0.7

SECTIONS = {
    "sports": "sports sport cricket firstcricket football tennis badminton hockey chess kabaddi olympics ipl",
    "entertainment": "entertainment movies movie-news bollywood hollywood tv television music web-series ott celebrities "
                     "art-entertainment regional-cinema",
    "current_affairs": "india india-news nation national world world-news international politics elections business economy "
                       "markets companies industry finance startups tech technology science ai",
    "other": "city cities astrology horoscope videos video photogallery photos blogs toi-blogs opinion editorial lifestyle "
             "life-style education edugraph viral trending-news brand-connect wwe aew esports gaming mobile-games "
             "roblox-news nfl college-football us liveblog live-blog web-stories agency-feeds",
}
TOPIC_OF_SECTION = {name: topic for topic, names in SECTIONS.items() for name in names.split()}
TOPICS = ("sports", "entertainment", "current_affairs")
GRIM = re.compile(
    r"\b(kill(s|ed|ing|er)?|dead|die[sd]?|dying|deaths?|murder\w*|rap(e|ed|es|ist)|suicides?|blasts?|bomb\w*|terror\w*|"
    r"assault\w*|molest\w*|pocso|funeral|last rites|stabb\w+|shot at|gunm[ae]n|shooting spree|airstrikes?|massacre|"
    r"crash(es|ed)? (kill|into)|drown\w*|electrocut\w*|abduct\w*|kidnap\w*|lynch\w*|corpse|autopsy|toll rises|demise|mourn\w*|condolences?|passe[sd] away|accidents?)\b", re.I)

URL_DATE = re.compile(r"/(20\d\d)/(\d\d|[A-Z][a-z][a-z])/(\d\d)/")
LIVE_PAGE = re.compile(r"live\b", re.I)
TITLE_TAIL = re.compile(
    r"(\s*\|\s*(photos?|videos?|exclusive|watch)|\s*[|-]\s*(news18|moneycontrol(\.com)?|india today|firstpost|mint))+\s*$", re.I)


def load_day(day, command, api=None, cache=ROOT / "cache", public=ROOT / "data" / "news"):
    """Return the day's stories with full text, fetching only what is not cached."""
    check_day(day, command)
    stories = clean(_fetch_raw(day, api or call_api, Path(cache) / "raw"), day)
    index = [{k: v for k, v in story.items() if k != "body"} for story in stories]
    Path(public).mkdir(parents=True, exist_ok=True)
    (Path(public) / f"{day}.json").write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
    return stories


# --- fetching ---------------------------------------------------------------

def _fetch_raw(day, api, folder):
    """Every raw article we need for one Indian day. The API filters by UTC date, so two searches per category."""
    with ThreadPoolExecutor(3) as pool:
        batches = pool.map(lambda category: _fetch_category(day, category, api, Path(folder) / day), CATEGORIES)
        return [article for batch in batches for article in batch]


def _fetch_category(day, category, api, folder):
    night_before = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    # The last hours of the previous UTC date are the first hours of this Indian day.
    articles = _page(day, night_before, category, 1, False, api, folder)["results"]
    first = _page(day, day, category, 1, True, api, folder)
    articles += first["results"]
    for number in _spread(first["pages"])[1:]:
        articles += _page(day, day, category, number, True, api, folder)["results"]
    return articles


def _spread(pages):
    """Up to MAX_PAGES page numbers, evenly spaced from first to last."""
    if pages <= MAX_PAGES:
        return list(range(1, max(pages, 1) + 1))
    return [1 + round(i * (pages - 1) / (MAX_PAGES - 1)) for i in range(MAX_PAGES)]


def _page(day, utc_date, category, number, oldest_first, api, folder):
    file = folder / f"{utc_date}_{category.split('/')[1]}_{number}.json"
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8"))
    found = api({
        "resultType": "articles", "articlesPage": number, "articlesCount": 100, "articlesSortBy": "date",
        "articlesSortByAsc": oldest_first, "lang": "eng", "categoryUri": category, "sourceUri": list(OUTLETS),
        "dateStart": utc_date, "dateEnd": utc_date, "isDuplicateFilter": "skipDuplicates", "articleBodyLen": -1})["articles"]
    # A UTC date covers parts of two Indian days. The other day may be locked, so it is dropped here.
    mine = [a for a in found["results"] if ist_day(a.get("dateTimePub") or a["dateTime"]) == day]
    page = {"pages": found["pages"], "results": mine}
    folder.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(page), encoding="utf-8")
    return page


def call_api(body):
    """One NewsAPI.ai search, with three tries. Errors never include the key."""
    data = json.dumps(body | {"apiKey": read_key("NEWSAPI_AI_KEY")}).encode()
    for wait in (2, 8, None):
        try:
            request = urllib.request.Request(API, data, {"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=45) as reply:
                answer = json.load(reply)
            if "articles" in answer:
                return answer
            problem = str(answer.get("error", "no articles in the reply"))[:200]
        except (urllib.error.URLError, TimeoutError) as error:
            problem = f"{type(error).__name__} {getattr(error, 'code', '')}"
        if wait:
            time.sleep(wait)
    raise RuntimeError(f"NewsAPI.ai failed three times: {problem}")


def read_key(name):
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name and value.strip():
            return value.strip().strip("\"'")
    raise RuntimeError(f"{name} is missing from .env")


# --- cleaning ---------------------------------------------------------------

def clean(raw_articles, day):
    """Usable stories for the day, at most STORIES_PER_TOPIC for each topic."""
    usable = {a["uri"]: a for a in raw_articles if _is_usable(a, day)}
    stories = [_to_story(group) for group in _group_by_event(sorted(usable.values(), key=lambda a: a["uri"]))]
    stories.sort(key=lambda s: (-s["outlets"], hashlib.sha256(s["id"].encode()).hexdigest()))
    return [s for topic in TOPICS for s in [x for x in stories if x["topic"] == topic][:STORIES_PER_TOPIC]]


def _is_usable(article, day):
    published, seen = article.get("dateTimePub"), article["dateTime"]
    if not published or ist_day(published) != day:
        return False
    if abs((ist_time(seen) - ist_time(published)).total_seconds()) > MAX_DATE_GAP_HOURS * 3600:
        return False
    if _url_day(article["url"]) not in (None, day):
        return False
    if LIVE_PAGE.match(article["title"]):
        return False
    body = article["body"] or ""
    return len(body) >= MIN_BODY and topic_of(article["url"]) != "other" and not is_grim(article["title"], body)


def _url_day(url):
    """The date written in the URL, such as /2026/Dec/10/, or None."""
    found = URL_DATE.search(url)
    if not found:
        return None
    style = "%Y %b %d" if found[2].isalpha() else "%Y %m %d"
    return datetime.strptime(" ".join(found.groups()), style).date().isoformat()


def topic_of(url):
    """Read the topic from the section names in the URL. Unknown sections are 'other'."""
    folders = urlparse(url).path.lower().strip("/").split("/")[:-1]
    topics = [TOPIC_OF_SECTION[name] for name in folders if name in TOPIC_OF_SECTION]
    if not topics or "other" in topics:
        return "other"
    return next((t for t in topics if t != "current_affairs"), "current_affairs")


def is_grim(title, body):
    """True for stories about death or violence, judged by the headline and opening line."""
    return bool(GRIM.search(title) or GRIM.search(body[:200]))


def _group_by_event(articles):
    """Group by the API's event id, then join groups whose headlines are nearly the same."""
    events = defaultdict(list)
    for article in articles:
        events[article["eventUri"] or article["uri"]].append(article)
    groups = []
    for group in events.values():
        words = _headline_words(group[0])
        twin = next((g for known, g in groups if _overlap(words, known) >= SAME_HEADLINE), None)
        if twin:
            twin.extend(group)
        else:
            groups.append((words, group))
    return [group for _, group in groups]


def _headline_words(article):
    return set(re.findall(r"[a-z0-9]{3,}", article["title"].lower()))


def _overlap(a, b):
    return len(a & b) / len(a | b) if a | b else 0


def tidy_title(title):
    """Drop endings such as '| Video | News18' that are not part of the headline."""
    return TITLE_TAIL.sub("", " ".join(title.split()))


def _outlet_name(source_title):
    return re.sub(r"^https?://(www\.)?|/$", "", source_title)


def _to_story(group):
    """Use the longest article for the text, and count how many outlets carried the story."""
    best = max(group, key=lambda a: (len(a["body"]), a["uri"]))
    return {"id": best["uri"], "title": tidy_title(best["title"]), "url": best["url"],
            "outlet": _outlet_name(best["source"]["title"]), "published": ist_time(best["dateTimePub"]).isoformat(),
            "topic": topic_of(best["url"]), "outlets": len({a["source"]["title"] for a in group}),
            "body": re.sub(r"\s*\n\s*", "\n", best["body"]).strip()}
