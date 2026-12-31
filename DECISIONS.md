# Decisions

Checked on 31 Dec 2026 unless a line says otherwise. Bhushan approved Gate 1 on 31 Dec 2026.

## 1. News source: NewsAPI.ai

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


## 2. Models: free keys only

Bhushan ruled out paid keys on 31 Dec 2026. The first plan used Gemini paid and Groq's Developer plan, at about $7 to $11.

| Job | Model | Free limit | Status |
|---|---|---|---|
| Player | a Nemotron model on NVIDIA's API | about 40 calls a minute, from user reports; NVIDIA does not publish it | needs the key |
| Creator | `openai/gpt-oss-120b` on Groq | 100 calls and 200K tokens a day, 8K tokens a minute | one test call worked |
| Fact and fairness check | `qwen/qwen3.8-27b` on Groq | the same, counted separately | one test call worked |

**Why this split:** the player makes the most calls (about 1,900), so it needs the service without a small daily cap. The three jobs still use three model families.

**Data rule:** NewsAPI.ai allows AI processing only if the provider does not keep the text for training.
- Groq says it keeps no inference data by default, apart from up to 30 days for troubleshooting or abuse checks.
- NVIDIA's trial terms (clause 2.3) say it will not store or use content after the session, apart from security logs, unless a model's own page says otherwise. Check that page before choosing. The same terms limit the trial to testing and evaluation, and restrict uploading personal information, so news about named people is a grey area.

**Rejected:**
- **Gemini free tier:** its terms let Google use submitted content to improve products, so it cannot be given article text. The key works for `gemini-3.1-flash-lite` and is confirmed as free tier.
- **Nemotron through OpenRouter:** third-party pages report 50 free calls a day unless you have bought credits. That is far too few for the player.

**Cost of staying free:** time. The creator has to read less: about 30 articles a day, cut to their opening 300 words or so. Even then I estimate 0.8M creator tokens for the whole project, or 4 to 5 days of Groq quota. The five learning rounds need about 175K tokens, which only just fits in one day.

## 3. Ask the player again only when the grid changes

**Choice:** one call returns a guess and confidence for every unsolved word. Code plays them from most to least confident. It calls the model again only after a correct answer reveals new letters.

**Why:** a wrong guess reveals nothing, so asking again would send the same information. This cuts calls to about 6 per play without changing what the player knows.

## 4. The creator works out each persona's patience from the records

**Problem:** the solve model alone overestimates scores, because it ignores words lost when a persona gives up early.

**Choice:** estimate patience from the visible miss streaks and `gave_up` flags. Then simulate plays with the predicted solve chances and count how often each persona lands on 5 or 6. The real limits are never given to the creator.

## 5. Two puzzles per day in Phase 6

A simulation with made-up hit rates (`tasks/power_check.py`) estimated how often the 95% bootstrap range would exclude zero over 8 days:

| True hit rate, before and after | 1 puzzle a day | 2 | 3 |
|---|---|---|---|
| 48% and 61% (the brief's toy result) | 20% | 32% | 42% |
| 48% and 75% | 54% | 82% | 93% |

With one puzzle a day we would miss a real 13-point gain four times out of five. Two a day helps, but a gain that small would still usually be missed. Every puzzle counts, so this is not picking the best. The write-up must not call an unclear result "no improvement".

## 6. Grid engine: random placement, then an independent check

**Choice:** start with one random word and add random words that cross it. Then redraw the grid and read every run of letters back off it, without trusting how it was built.

**Alternatives:** asking an LLM for the layout (Bhushan's brief ruled this out from his own test), or a constraint solver (an extra dependency we do not need).

**Evidence:** 136 different valid layouts a second from 42 dummy words, on this laptop. The first version managed 51. About 12% of tries end in a full 8-word grid.

## 7. The referee enforces the rules of play

It refuses a retry with no new letter, a second go at a solved word, a guess after giving up, and a second play of the same puzzle. It will not hand over a record while words are untried. Guesses are tidied to capital letters, so "wicket " counts as WICKET.

The strict validator runs the original checker, then replays every attempt through the referee. That catches eight kinds of mistake that `check_puzzle.py` accepts, such as a play that stops early. All 1,000 random puzzles passed both.
