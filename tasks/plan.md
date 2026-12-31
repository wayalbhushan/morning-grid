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
| `llm.py` | one client: cache by content hash, backoff, call counts | |
| `grid.py` | place words, number them, write the puzzle JSON | |
| `referee.py` | hold answers, say right or wrong, apply give-up limits | |
| `validate.py` | stricter checks than `check_puzzle.py` | |
| `clues.py` | clue checks the creator may use | referee |
| `game.py` | run plays, log counted ones, guard the frozen player | |
| `player.py` | what a persona knows, guesses, confidence | answers, topics, sources, creator |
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

## Budget: free keys only

The player row uses averages measured on dev days: about 6 calls a play and 42,000 tokens in for each call. The rest are estimates.

| Job | Service | Calls | Tokens | Time on the free limit |
|---|---|---|---|---|
| Player | NVIDIA | about 1,700 for about 280 plays | about 70M, almost all of it reading | a few hours |
| Creator | Groq, gpt-oss-120b | about 250 | about 0.8M | 4 to 5 days |
| Checker | Groq, Qwen | about 150 | about 0.6M | about 3 days, alongside the creator |
| News | NewsAPI.ai | about 500 searches | | free tokens |

## Risks

| Risk | Effect | What we do |
|---|---|---|
| News source not agreed or key late | Blocks Phase 2 onward | Phase 1 needs no news or models, so it can start first |
| Free NewsAPI.ai access reaches back only 30 days | 10 Dec drops out around 9 Jan | Fetch dev days as soon as the key works |
| Free Groq quota takes 4 to 5 days in total | May not fit the deadline | Cache every reply, work on dev days early, cut article length |
| 15 plays in learning is little data | Weak or noisy gain | Neutral priors, variety in early rounds, honest ranges |
| Phase 6 misses a real gain | Unclear result | Two puzzles a day, and also report average distance from the band |
| Player solves too much from general knowledge | Clues stop mattering | Compare notes with open book on dev days before freezing |
| Final day 2 Jan is only complete at midnight IST | Earliest submission is 3 Jan with these final days | Confirm the date before the final run |

## Assignment and brief compared

I found no direct conflict. Two points to know:
- The assignment says each persona "reads full articles". Ours has its 40 articles open while it plays, which a real person would not. The one-pager should say so.
- The assignment says "headlines only" for other topics. Our player sees the 20 most widely carried headlines of the 40 in each other topic, as nobody reads them all.
- The assignment does not mention retrying a word. The brief allows it, and the checker accepts it.
