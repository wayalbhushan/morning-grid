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
| Player | `nvidia/nemotron-3.5-super-vl-120b-a12b` on NVIDIA's API | about 40 calls a minute, from user reports; NVIDIA does not publish it | chosen and tested, see section 11 |
| Creator | `openai/gpt-oss-120b` on Groq | 100 calls and 200K tokens a day, 8K tokens a minute | one test call worked |
| Fact and fairness check | `qwen/qwen3.8-27b` on Groq | the same, counted separately | one test call worked |

**Why this split:** the player makes the most calls (about 1,700), so it needs the service without a small daily cap. The three jobs still use three model families.

**Data rule:** NewsAPI.ai allows AI processing only if the provider does not keep the text for training.
- Groq says it keeps no inference data by default, apart from up to 30 days for troubleshooting or abuse checks.
- NVIDIA's trial terms (clause 2.3) say it will not store or use content after the session, apart from security logs, unless a model's own page says otherwise. This model's page, read on 31 Dec 2026, points to the same terms. The same terms limit the trial to testing and evaluation, and restrict uploading personal information, so news about named people is a grey area.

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

## 8. Topic comes from the section in the URL

**Choice:** read the section names in the link, such as `/sports/` or `/movies/`. Unknown or unwanted sections (city news, horoscopes, wrestling shows, videos, opinion) are dropped.

**Alternatives:** the API's own categories, which are noisy, or asking an LLM about every article, which would use up scarce free quota.

**Evidence:** I read 135 stories from 11 to 13 Dec, days the rules were not tuned on. One was in the wrong topic: The Game Awards, filed under technology. This was one reader's judgement.

## 9. Keep the 40 most widely carried stories per topic

**Choice:** merge articles about the same event, count how many outlets carried it, and keep the top 40 per topic. Ties are broken by a fixed hash, so the result never depends on input order.

**Why:** stories that many outlets carried are the ones a real reader is most likely to have seen.

**Counts on dev days**

| Day | Articles read | Stories: sports / entertainment / current affairs | Kept |
|---|---|---|---|
| 10 Dec | 3,726 | 198 / 139 / 515 | 40 each |
| 11 Dec | 3,673 | 187 / 146 / 457 | 40 each |
| 12 Dec | 3,488 | 182 / 150 / 361 | 40 each |
| 13 Dec | 3,498 | 147 / 141 / 344 | 40 each |

**Known limits:**
- We read up to 8 pages per category, spread over the day, so large categories are sampled and the outlet counts are minimums.
- Merging is not perfect. Two stories about one match can both survive, so the creator must check for this when it picks words.
- The filter for death and violence uses keywords in the headline and opening line. It drops some harmless stories and may miss some grim ones.

**Cost:** 37 to 39 tokens a day. Four days used 152, so the other 16 need about 620 of the roughly 1,800 left. Raw replies are cached, so changing the cleaning rules costs nothing.

## 10. Published dates

An article is kept only if its published time falls on that day in India, it was first seen within 24 hours of that time, and any date in its URL agrees.

**Evidence:** 555 articles had a date in the URL, all from one outlet. The API's date matched 523 of them. The other 32 were one day off, and those I looked at were published soon after midnight.

**Not done yet:** opening the page itself to confirm the date. That will be done for the words used in a puzzle, after checking that publisher's terms.

## 11. The player: open book, answers in four confidence words

**Choice:** `nemotron-3.5-super-vl-120b-a12b`, thinking off, temperature 0. Each persona has the 40 full articles of its own topic open, plus the 20 most widely carried headlines of each other topic. It rates each guess as none, guess, likely or certain. "None" is played as a blank.

**Rejected: playing from recall notes.** The brief suggested it, expecting open book to solve far too much. I tested both on 8 rough dev puzzles, with three personas and three plays each:

| | Notes | Open book |
|---|---|---|
| Words solved of 8, average of each run | 5.4 to 6.0 | 5.8 to 5.9 |
| Own-topic words solved, of those tried | 72% to 80% | 92% to 95% |
| Other-topic words solved, of those tried | 70% to 73% | 65% to 66% |
| Same score all three times | 8 of 24 | 11 of 24 |
| Within 1 word all three times | 17 of 24 | 22 of 24 |

With notes, a sports fan was barely better at sport than at anything else, so the personas were nearly the same reader. Open book did not solve more overall, was steadier, and matches the assignment's words, "reads full articles".

**Cost of this choice:** no real person remembers their own topic this well. That must be said in the write-up.

**Also tried:** about 30 notes per 10 articles instead of 12. I stopped after 17 plays. Own-topic words went from 73% to 77% on the same plays, and some replies were cut off.

**Thinking mode:** off. With it on, replies came back empty or too late in most plays, so there is no fair comparison.

**Confidence in words, not percentages:** asked for a number, the model sometimes rated every answer 0, including right ones. That happened in 13 of 245 replies and produced false scores of 0 and 1.

**Noise to remember:** the same puzzle replayed moved in or out of the 5 to 6 band, or across it, in 7 of 24 cases. A small change between rounds can be the player, not the creator.

**Evidence:** `data/player_tests.json`, made by `scripts/compare_player.py` and `scripts/player_report.py`. The dev puzzles were rough drafts, so these scores say nothing about the creator.

## 12. What the Phase 3 audit changed

A fresh agent was told to break the rules. It reported 12 points.

**Fixed, each with a test:**
- A cut-off or incomplete model reply was scored as "knew nothing". It is now asked again, and never saved.
- The frozen hash missed `days.py` and the persona descriptions. Both are in it now.
- Nothing forced a counted puzzle to be played once by the frozen player. `game.play_counted` now does: it checks the hash, logs each play, and returns the first result if asked again.
- The leak tests were too loose. They now compare the whole view and the whole prompt.
- Importing the validator also loaded the give-up limits. The clue check moved to `clues.py`, which the creator can import safely.
- Two plays asking the same question at once could get different answers. The second now waits for the first.
- A UTC date covers two Indian days, so articles from 14 Dec, a locked day, were saved with 13 Dec. They are now dropped before saving.

**Accepted as limits:**
- Call counts are safe for one run at a time, not two at once. Groq's own token limit is handled by waiting when it says so.
- NVIDIA could change the model behind the same name. Each reply now stores the name it reports, but the hash cannot detect a change on their side.
- Final days are not pinned by a test until the submission date is known.
