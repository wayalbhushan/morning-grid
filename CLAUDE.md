# News crossword engine: working rules

The assignment PDF wins over the build brief if they disagree. Review gates are at the end of Phases 0, 4 and 7. Stop at each one and wait for Bhushan's yes.

## Rules that must never be broken

1. **The creator learns only from play records** (attempts, guesses, solved counts, `gave_up`) and its own puzzle. It never reads the player's prompt, code or settings. Nobody tells it what each persona reads or when each gives up.
2. **No trial plays.** In the learning rounds and the final run, each puzzle is played once and counted. Never play several and keep the best. Never re-roll a final puzzle because of its score.
3. **The player is frozen before round 1.** Hash its prompt, model name, settings and code. Every log entry carries the hash. The run stops if the hash changes.
4. **The player sees only a stripped view:** grid shape, clue, length and revealed letters. No answers, topics, sources or evidence. A separate referee holds the answers and says only right or wrong.
5. **News days are split and locked** in `config/days.json`. Code refuses a final day outside the `final` command, and refuses a validation day during learning.
6. **No hand edits between rounds.** Only code writes the learned state file.
7. **Never sabotage round 1.** The starting creator is an honest first attempt with neutral settings. If round 1 scores well, report that.
8. **Never invent** a result, news item, date or URL. If the improvement is weak, the write-up says so.
9. **Stay inside free or agreed API limits,** one key per service. No key rotation.
10. **Small, frequent commits** with plain messages. Secrets stay in `.env`.

Each rule gets an automated test where one is possible. The rule-to-test map is in `tasks/plan.md`.

## News sources

- Read a publisher's terms and robots.txt before fetching from it. Do not fetch from the Guardian, Hindustan Times or Indian Express. `DECISIONS.md` says why.
- Never commit article text. Commit URLs, headlines, dates and short evidence quotes. Full text stays in `cache/`, which git ignores.
- Article text goes only to model tiers that do not train on it. That rules out Gemini's free tier.
- A news day is midnight to midnight IST.

## Code

- Python 3.11+, few dependencies, readable names, short functions, no agent framework.
- Write the failing test first for the grid, referee, validator and day locks.
- `check_puzzle.py` is the original from dubdub. Never edit it.
- Record every real choice in `DECISIONS.md`: choice, alternatives, why, evidence.
