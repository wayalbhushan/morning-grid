# Tasks

## Phase 0
- [x] Read the assignment, sample and checker
- [x] Check terms, robots.txt and access for news sources
- [x] Check current model names, limits, prices and data policies
- [x] Propose the day split, cost and design changes
- [x] Count NewsAPI.ai articles per topic for 10 Dec, with sample headlines
- [x] One real call to each Groq model
- [x] One real call to the creator model (Gemini 3.1 Flash-Lite; 3.8 Flash was unavailable)
- [ ] Paid tier on for Gemini and Groq
- [ ] **GATE 1: Bhushan says yes**

## Phase 1: grid and referee, no LLM
- [ ] Placer and numbering. Done when every generated grid has 8 connected words and no stray runs. Test: `tests/test_grid.py`
- [ ] Referee and give-up rules. Done when a miss on the last word, a retry and a blank are all handled. Test: `tests/test_referee.py`
- [ ] Stricter validator. Done when it rejects a play that stops early, which `check_puzzle.py` accepts. Test: `tests/test_validate.py`
- [ ] 1,000 random puzzles with dummy plays pass `check_puzzle.py`

## Phase 2: news
- [ ] Fetch and cache one IST day, with published dates checked. Test: `tests/test_news.py`
- [ ] Classify and dedupe. Done when dev days have 25 or more articles per topic, or thin days are reported
- [ ] Day locks. Test: `tests/test_day_locks.py`

## Phase 3: player
- [ ] LLM client with cache, backoff and call budget. Test: `tests/test_llm.py`
- [ ] Player with the stripped view. Test: `tests/test_player_view.py`
- [ ] Compare notes with open book, and measure replay variation, on dev days
- [ ] Freeze and hash. Run the auditor

## Phase 4: creator
- [ ] Candidates with evidence quotes. Done when every quote is found in its article
- [ ] Clues at three levels, then the fact and fairness check
- [ ] Grid choice by simulated plays and quality
- [ ] **GATE 2: Bhushan plays 2 puzzles**

## Phase 5: learning
- [ ] Solve model and patience estimate. Test on made-up players with known answers
- [ ] Playbook with trial and removal of rules
- [ ] `learn` command, resume and logs. Rehearse on dev days, reset, tag, run once. Run the auditor

## Phase 6: evidence
- [ ] Four versions on 8 validation days, bootstrap ranges by day, replays, clue quality check. Run the auditor

## Phase 7: review
- [ ] README, `demo`, `explain`, two charts
- [ ] **GATE 3: code walk-through and 10 questions**

## Phase 8: final
- [ ] Confirm the submission date, then run `final` once
- [ ] Check all three files, URLs and dates. Test a fresh clone. Write `one_page_facts.md`
