# Decisions

Checked on 31 Dec 2026 unless a line says otherwise. "Proposed" means Bhushan has not agreed yet.

## 1. News source: NewsAPI.ai (proposed)

**Why:** it is the only source I found that supplies full article text, reaches back 30 days, and whose terms allow processing with AI systems. The condition is that the AI provider must not keep the text to train its models. The free plan is 2,000 one-time tokens. The plans page describes one token as a search of the last 30 days; a third-party review puts that at up to 100 articles.

**Tested on 10 Dec (IST)** with `scripts/probe.py`, 20 Indian publishers, and only articles of 800 or more characters:

| API category | Articles |
|---|---|
| Sports | 311 |
| Entertainment | 285 |
| Business | 213 |
| Politics | 100 |
| Technology | 313 |

These counts come before our own cleaning, and an article can sit in more than one category. The categories are noisy: a murder trial appeared under entertainment, and wrestling shows fill much of sport. Phase 2 needs its own topic check. I read at most 400 articles per category, so the true counts may be higher. That run cost 20 tokens and an earlier test cost about 5, so 20 news days should fit in 2,000 tokens.

**Open risk:** the terms say free access is for evaluation and private prototypes, and not for a project with "commercial or institutional value". An internship assignment is a grey area. They also say that publisher copyright stays our responsibility.

| Rejected | Evidence |
|---|---|
| Guardian Open Platform | Terms clause 6(g) bans using the content with AI, and bans automated tools. The free `test` key also returned 401. |
| Hindustan Times pages | Terms ban robots, page-scraping and similar tools. |
| Indian Express pages | robots.txt blocks `Claude-User`, `ClaudeBot` and other AI agents by name. |
| The Hindu, NDTV, ESPNcricinfo | Returned 403 to a script. |
| Times of India archive | The day sitemap returned 403. I did not find its terms page. |
| GDELT as the main source | One query for 10 Dec IST gave 129 articles, none clearly about sport, plus many horoscopes and local notices. One call before it and six after it were throttled (429), even with 15 seconds between them. It has no article text. |
| GNews, NewsData.io | Full text needs a paid plan. |
| World News API | Terms limit caching to one hour, and only with permission. We need a lasting cache for replay. |

One honest note: before reading Indian Express's robots.txt I had already fetched its 10 Dec sitemap and one section page. I stopped after reading the file. Nothing from the site goes into the project.


## 2. Models (proposed)

**Real calls made:** `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` both answered in under a second. With a new key, `gemini-3.1-flash-lite` answered in 1.1 seconds. `gemini-3.8-flash` returned 503 (busy) once and timed out once. The Gemini key is on the free tier: `gemini-4-neon`, which has no free tier, returned a free-tier quota error. So no article text may go to Gemini until billing is on.

| Job | Model | Paid price per 1M tokens (in / out) |
|---|---|---|
| Creator: answers, clues, playbook | `gemini-3.1-flash-lite`, compared with `gemini-3.8-flash` on dev days | $0.25 / $1.50, and $1.50 / $7.50 from 1 Jan |
| Fact and fairness check | `qwen/qwen3.8-27b` on Groq | $0.80 / $4.00 |
| Player | `openai/gpt-oss-120b` on Groq | $0.33 / $0.71 |

**Why three families:** the player and checker should not share the creator's habits.

**Why not the free tiers:**
- Gemini's unpaid terms let Google use submitted content to improve its products. That breaks NewsAPI.ai's condition. The paid tier does not do this.
- Groq's rate-limit page lists 10 requests a minute, 100 requests a day and 8K tokens a minute for each of these models. The player needs about 1,900 calls, or 19 days at that rate. Response headers from our key confirm the 100 requests a day and 8K tokens a minute.

Groq says it does not keep inference data by default, apart from up to 30 days for troubleshooting or abuse checks. Zero data retention can be switched on in its settings.

## 3. Ask the player again only when the grid changes (proposed)

**Choice:** one call returns a guess and confidence for every unsolved word. Code plays them from most to least confident. It calls the model again only after a correct answer reveals new letters.

**Why:** a wrong guess reveals nothing, so asking again would send the same information. This cuts calls to about 6 per play without changing what the player knows.

## 4. The creator works out each persona's patience from the records (proposed)

**Problem:** the solve model alone overestimates scores, because it ignores words lost when a persona gives up early.

**Choice:** estimate patience from the visible miss streaks and `gave_up` flags. Then simulate plays with the predicted solve chances and count how often each persona lands on 5 or 6. The real limits are never given to the creator.

## 5. Two puzzles per day in Phase 6 (proposed)

A simulation with made-up hit rates (`tasks/power_check.py`) estimated how often the 95% bootstrap range would exclude zero over 8 days:

| True hit rate, before and after | 1 puzzle a day | 2 | 3 |
|---|---|---|---|
| 48% and 61% (the brief's toy result) | 20% | 32% | 42% |
| 48% and 75% | 54% | 82% | 93% |

With one puzzle a day we would miss a real 13-point gain four times out of five. Two a day helps, but a gain that small would still usually be missed. Every puzzle counts, so this is not picking the best. The write-up must not call an unclear result "no improvement".
