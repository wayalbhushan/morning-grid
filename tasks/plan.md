# Plan: news crossword engine

Sources: the assignment PDF and Bhushan's build brief. Choices and evidence are in `DECISIONS.md`. Tasks are in `tasks/todo.md`.

## How it fits together

```
news (one IST day) -> creator -> puzzle -> referee <-> player (stripped view only)
                         ^                    |
                         |                    v
                   learned state  <------ play records
```

| Module | Job | Must not touch |
|---|---|---|
| `news.py` | fetch, clean, classify, dedupe, cache, enforce day locks | |
| `llm.py` | one client: cache by content hash, backoff, call and token counts | |
| `grid.py` | place words, number them, write the puzzle JSON | |
| `referee.py` | hold answers, say right or wrong, apply give-up limits | |
| `validate.py` | stricter checks than `check_puzzle.py` | |
| `player.py` | notes, guesses, confidence | answers, topics, sources, creator |
| `creator.py` | candidates, clues, checks, choice of grid | player, give-up limits |
| `learn.py` | solve model, patience estimate, playbook, state file | player, give-up limits |
| `cli.py` | `learn`, `validate`, `final`, `demo`, `explain` | |

## How each rule is tested

| Rule | Test |
|---|---|
| 1 | Imports of `creator.py` and `learn.py` never reach `player.py` or the limits. The learner accepts only play records and its own puzzle. |
| 2 | The run log has exactly one set of three plays per learning and final puzzle. A second play of the same puzzle raises an error. |
| 3 | Changing one character of the player's prompt, settings or code stops the run. |
| 4 | The object sent to the player has an exact list of allowed fields. No answer, topic or URL appears in the prompt it builds. |
| 5 | Loading a final or validation day from the wrong command raises an error. |
| 6 | The state file carries a hash. An edited file stops the run. |
| 7 | The round 1 state equals the neutral defaults in code. |
| 8 | Every evidence quote is found word for word in the cached article, and URL and date match the source record. |
| 9 | The client enforces a call budget per service. |
| 10 | A test scans tracked files for key patterns. |

Rule 7's intent, and whether notes leak too much news, need a person or the auditor to judge.

## Cost estimate

Assumptions: 75 articles a day at about 700 tokens each, 20 news days, about 103 puzzles (dev and rehearsal 11, learning 5, validation 64, replays 20, final 3), and 6 calls per play. I will replace these with measured numbers after Phase 3.

| Job | Calls | Tokens in / out | Paid cost |
|---|---|---|---|
| Player, gpt-oss-120b | about 1,900 | 7.6M / 2.1M | about $4 |
| Creator, Gemini 3.1 Flash-Lite | about 190 | 1.3M / 0.4M | about $1 (about $5 on 3.8 Flash) |
| Checker, Qwen 3.8 27B | about 150 | 0.45M / 0.3M | about $1.60 |
| NewsAPI.ai | about 150 searches | | free tokens |

Total: about $7 to $11. Suggested hard cap: $20 across both model services.

## Risks

| Risk | Effect | What we do |
|---|---|---|
| News source not agreed or key late | Blocks Phase 2 onward | Phase 1 needs no news or models, so it can start first |
| Free NewsAPI.ai access reaches back only 30 days | 10 Dec drops out around 9 Jan | Fetch dev days as soon as the key works |
| 15 plays in learning is little data | Weak or noisy gain | Neutral priors, variety in early rounds, honest ranges |
| Phase 6 misses a real gain | Unclear result | Two puzzles a day, and also report average distance from the band |
| Player solves too much from general knowledge | Clues stop mattering | Compare notes with open book on dev days before freezing |
| Final day 2 Jan is only complete at midnight IST | Earliest submission is 3 Jan | Confirm the date before the final run |

## Assignment and brief compared

I found no direct conflict. Two points to know:
- The assignment says each persona "reads full articles". Our player reads them, then plays from notes. The one-pager should say so.
- The assignment does not mention retrying a word. The brief allows it, and the checker accepts it.
