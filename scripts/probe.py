"""Phase 0 checks: one small call per model, and article counts for one dev day.
Usage: python scripts/probe.py models | news 2026-12-10
Never prints a key. Full article text goes only to cache/, which git ignores."""
import json, sys, time, urllib.error, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))
GEMINI = ["gemini-3.1-flash-lite", "gemini-3.8-flash"]
GROQ = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
CATEGORIES = {"sports": "news/Sports", "entertainment": "news/Arts_and_Entertainment",
              "business": "news/Business", "politics": "news/Politics", "tech": "news/Technology"}
# Indian publishers, leaving out the ones whose terms or robots.txt we found to rule us out.
SOURCES = ["timesofindia.indiatimes.com", "economictimes.indiatimes.com", "indiatoday.in", "news18.com", "dnaindia.com",
           "firstpost.com", "deccanherald.com", "moneycontrol.com", "business-standard.com", "newindianexpress.com",
           "deccanchronicle.com", "telegraphindia.com", "tribuneindia.com", "zeenews.india.com", "freepressjournal.in",
           "bollywoodhungama.com", "pinkvilla.com", "sportskeeda.com", "mid-day.com", "outlookindia.com"]
MAX_PAGES = 4
PROMPT = 'Reply with JSON only: {"answer": the five-letter fruit that keeps the doctor away}'


def load_keys():
    lines = (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
    return {k.strip(): v.strip().strip("\"'") for k, v in (x.split("=", 1) for x in lines if "=" in x)}


def post(url, body, headers, keys):
    request = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "User-Agent": "crossword-engine/0.1", **headers})
    try:
        with urllib.request.urlopen(request, timeout=45) as reply:
            return reply.status, json.load(reply), dict(reply.headers)
    except urllib.error.HTTPError as error:
        text = error.read().decode(errors="replace")[:400]
        for value in keys.values():
            text = text.replace(value, "[key]") if value else text
        return error.code, text, dict(error.headers)


def probe_models(keys):
    for model in GEMINI:
        start = time.time()
        status, reply, _ = post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                {"contents": [{"parts": [{"text": PROMPT}]}]}, {"x-goog-api-key": keys["GEMINI_API_KEY"]}, keys)
        ok = status == 200
        print(model, status, f"{time.time()-start:.1f}s", reply["candidates"][0]["content"]["parts"][-1]["text"] if ok else reply)
        if ok: print("   usage", reply.get("usageMetadata"))
    for model in GROQ:
        start = time.time()
        status, reply, headers = post("https://api.groq.com/openai/v1/chat/completions",
                                      {"model": model, "temperature": 0, "messages": [{"role": "user", "content": PROMPT}]},
                                      {"Authorization": f"Bearer {keys['GROQ_API_KEY']}"}, keys)
        print(model, status, f"{time.time()-start:.1f}s", reply["choices"][0]["message"]["content"] if status == 200 else reply)
        print("   limits", {k: v for k, v in headers.items() if k.lower().startswith("x-ratelimit-limit")})


def fetch_topic(day, category, keys):
    """Read back from the newest article until we pass the start of the IST day."""
    previous = (datetime.fromisoformat(day) - timedelta(days=1)).date().isoformat()
    articles, total = [], 0
    for page in range(1, MAX_PAGES + 1):
        body = {"apiKey": keys["NEWSAPI_AI_KEY"], "resultType": "articles", "articlesPage": page, "articlesCount": 100,
                "articlesSortBy": "date", "lang": "eng", "categoryUri": category, "dateStart": previous, "dateEnd": day,
                "sourceUri": SOURCES, "isDuplicateFilter": "skipDuplicates", "articleBodyLen": -1}
        status, reply, headers = post("https://eventregistry.org/api/v1/article/getArticles", body, {}, keys)
        if status != 200 or "articles" not in reply:
            print("error", status, str(reply)[:300]); break
        total, batch = reply["articles"]["totalResults"], reply["articles"]["results"]
        articles += batch
        if not batch or ist_time(batch[-1]).date().isoformat() < day: break
    return articles, total, page, {k: v for k, v in headers.items() if "token" in k.lower()}


def ist_time(article):
    return datetime.fromisoformat(article["dateTimePub"].replace("Z", "+00:00")).astimezone(IST)


def probe_news(day, keys):
    if day not in json.loads((ROOT / "config/days.json").read_text())["dev"]:
        sys.exit("probe reads dev days only")
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(lambda c: fetch_topic(day, c, keys), CATEGORIES.values()))
    for topic, (articles, total, pages, tokens) in zip(CATEGORIES, results):
        (ROOT / f"cache/probe_{day}_{topic}.json").write_text(json.dumps(articles), encoding="utf-8")
        today = [a for a in articles if ist_time(a).date().isoformat() == day]
        full = [a for a in today if len(a.get("body") or "") >= 800]
        print(f"\n== {topic}: {total} over 2 UTC days, read {len(articles)} in {pages} pages; "
              f"{len(today)} on {day} IST, {len(full)} with 800+ characters", tokens)
        print("  ", Counter(a["source"]["title"] for a in full).most_common(8))
        for a in full[::max(1, len(full) // 8)][:8]: print("   -", a["title"][:110], "|", a["source"]["title"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    probe_models(load_keys()) if sys.argv[1] == "models" else probe_news(sys.argv[2], load_keys())
