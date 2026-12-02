# Decisions

Entries are concise, keyed `## YYYY-MM-DD slug`, rewritten in place when superseded.

## 2026-09-27 replace-in-place
Main is replaced by the lightweight stdlib package (`litharness/`); history is preserved. The
legacy incumbent remains at tag `legacy/incumbent-2026-09-27` and branch `legacy/main`, Lite at
`legacy/lite-2026-09-27`. Ignored data lives in `C:\DEV\LitHarness-archive` under a manifest.

## 2026-09-27 data-root
Serials live under `$LITHARNESS_HOME` (default `~/LitHarness-data`), outside every git tree.
Nothing is deleted: `redraw` moves chapters to `attempts/<utc>/`; every call stores its request,
events, `final.md`, and SHA-256 receipt. Third-party prose never enters the repository.

## 2026-10-02 model-and-voice
One subscription agent writes for the project (`agent codex|agy|claude[:model[:effort]]`). Close
third person, past tense. Calls run via `transport.send` from an empty temp dir outside git
(`canary` pins each CLI). `--DANGER-API-USE` routes one command to the Messages API.

## 2026-11-28 commercial-litrpg-redesign
Audit against top LitRPG/Isekai/Progression Fantasy (Primal Hunter, Defiance of the Fall, Path of
Ascension, Randidly Ghosthound, Top-30 RoyalRoad) showed the old 1,500w rebuild produced clipped 6w
sentences, 8w paragraphs, and grim utility premises. Redesign: expanded Series Bible (<=2,200w) with
6-chapter Opening Arc; 2,400w chapter target (1,000-4,000 allowed; MAX_REQUEST 80k); 3-stage chapter
loop (`plan` -> `draft` -> `polish` guided by Top-15 RR rhythm/voice diagnostics and `state.md`).

## 2026-11-28 sheet-card-isolation-and-momentum
Code still owns `sheet.txt` (up to 24 lines; whole numbers including 0, Ladder ranks, pools `n/m`).
`sheet.fields()` skips subfields inside Skill/Item/Quest cards and non-hero notice labels so a
`[Skill Seed: ...]` / `[Rank: Copper]` card never downgrades a higher-rank hero. `normalize()`
preserves em-dashes (`—`), strips blockquote prefixes on brackets, and groups consecutive `[...]`
lines into contiguous System blocks. `sheet.rises()` accepts pool-fill rises (`0/1 -> 1/1`) and
pool-max expansions. After any chapter with no tracked sheet rise, the next chapter's plan requires
a concrete numeric/rank rise so LitRPG progression momentum never stalls across chapters.

## 2026-11-28 non-strangling-checks-and-offline-recall
Removed the overbroad `money` hard-fail check (which pushed pitches away from guilds, bounties,
loot value, and normal jobs into bleak disaster cliches); narrow bureaucracy/drudgery hits remain
an inert report in `report.md`. Replaced regex sentence-swapping with the whole-chapter `polish`
stage. `recall.py` tries local Ollama `embeddinggemma-2:270m` and falls back automatically to
stdlib TF-IDF cosine similarity so chapters 3+ never crash offline.

## 2026-11-28 lean-stdlib-guards
Runtime remains pure stdlib Python (only `transport.py` imports `subprocess`), capped at <=2,200
total physical lines (any file <=400), prompts <=2,000 words, tests <= runtime lines and serial
under 15s, with zero third-party prose tracked in git (`tests/test_guards.py`).

## 2026-11-29 v3-voice-richness-and-card-guards
Forensics against 71 Top-50 RoyalRoad 3rd-person chapters exposed a `gpt-6.1-sol` safety-gantry /
cramped-prop attractor (`rail`/`brass`/`shelf`/`heel`/`thumb`/`ribs`/`gap`/`strip`/`seam`/`hauled`),
clipped diction (`word_len 4.12` vs `4.49`, `comma 37.6/1k` vs `57.4/1k`), and card-line sheet leaks.
Switched Codex default to `gpt-6.2-sol`; calibrated `PITCH`/`DRAFT`/`POLISH` and `tells.diagnose()`
(`start_article`, `ly_1k`, `quest_1k`, `spatial_1k`, `glue_1k`, `prop_1k`, `hype_1k`, `word_len`,
`multi_speaker`, ellipsis sentence-joining, `Current draft rhythm:` polish anchoring); split
`sheet.fields()` into `ENTITY_CARD` vs `ITEM_CARD` with Ladder-jump and suffix notice guards;
hardened `transport.py` quota/auth non-retry errors and `serial.redraw()` manifest cleanup.

## 2026-11-30 antigravity-agy-backend
Added Antigravity CLI (`agy`, default `gemini-4-neon`, effort `medium`) in `transport.py` with
stream-json I/O, strict tool/credit isolation (`useG1Credits=false`), `input_tokens + cache_read_tokens`
accounting, Windows `_tempdir()` cleanup, and `canary agy` version pinning.

## 2026-12-01 arena-and-hierarchical-rl-tuner
Built `arena.py` (blinded, order-swapped, cross-family Bradley-Terry Elo, 55/45 head+tail trimming,
bias & shuffled-control calibration; 600 calls across `cup-01`..`cup-10`, 80-100% consistency, 40-53%
Slot-A neutrality, 100% control detection) and `tuner.py` (3-tier hierarchical contextual REINFORCE:
Tier-1 `polish-step` per-beat `opening`/`middle`/`climax`, Tier-2 `step` Arc RL, Tier-3 `promote`
championship feedback, orthogonal 2x backend/beat features, beat-merged `tuning.json` in `serial.py`).
Hardened `sheet.py` (trial/quest cards & `Trial: Passed` exits, middle-label `cost`/`award`, `uses`,
`contestants`, `surviving`, leaderboard/timer/recommended filters), `tells.py` (`chained_and`,
directional `the_way`), `prompts.py` (2-scene budgets, tight 5-15/20-100 stats, ch 6/12 personal-promise
finale payoff, felt-cost buildcraft), and `serial.py` (calibrated polish anti-bloat cap `1.03x`/`1.25x`).
Verified across `cup-06`..`cup-10`: RL-tuned `cultivation-v109-rl` won 4 straight titles (`cup-07` 1994
Elo 10-0-0, `cup-08` 12ch 1775 Elo 8-1-1, `cup-09` 1872, `cup-10` 2002 10-0-0; `+275` Elo over prior
champ on same brief); held-out 3-tier RL `isekai-v114-rl` hit 1727 Elo (`+229` over earlier RL); hybrid
`hybrid-v118-rl` (`agy` pitch/plan + `codex` draft/beat-polish) hit 1637 Elo (`+646` over `dungeon-neon`).

## 2026-12-02 24ch-novel-and-all-rl-parity
Extended `cultivation-v109-rl` to 24 chapters (55,565w, 4 arcs): 72/72 draw-1, 24/24 RR `0-2` band
(22/24 `surface 0/3`), 9 spotless sheet labels, and 8 straight Arena titles (`cup-07`..`cup-14`,
including `cup-11` 24ch championship at 100% consistency, 50% Slot-A, 100% shuffled-control beat).
Converged 24-episode Tier-1 beat RL (`rl-v1`, `codex:climax` 14-2 / 88% with `high` + `punchy-dialogue`,
beating `cyber-v119-rl/ch06` 4-0 and `cultivation-v109-rl/ch12` 3-1) produced cross-genre 3-tier RL
contenders (`cyber-v119-rl` #2 at 1586 Elo & tied #1 on `codex` at 1757; `regressor-v119-rl` 12ch
36/36 draw-1, 7 spotless sheet labels, 1644 Elo in `cup-12`). Waves 120-122 encoded the Top-3 Arena
pattern into `PITCH`/`PLAN` (recurring adaptive rival escalating with the build + finale chaining 2+
earlier skills/wounds into one payoff), refreshed Codex's protagonist avoid list (`Aruq`/`Iru`/`Iruq`),
and filtered `opened`/`compatibility` bloodline notices in `sheet.py`.

## 2026-12-02 12ch-championship-and-arc2-hook-retention
Expanded `regressor-v119-rl` (36/36 draw-1, 12/12 RR band) and `cyber-v119-rl` (37/37 draw-1, 12/12
`surface 0/3`, 9/12 at `0 of 6`) to 12ch and converged Tier-1 RL to 30 episodes (deviations from
learned beat policy lost 0-4). In `cup-15` (12ch championship `--chapters 1,6,12`), `cultivation-v109-rl`
won its 9th straight title (1670 Elo, 3-1 over `cultivation-v86-codex` on same brief), and `cyber-v119-rl`
swept `cyber-neon` 4-0 (+381 Elo, #2 on `codex` 1617). Waves 123-124 filtered `attached`/`records`/`population`
notices in `sheet.py` and updated `PLAN` so Arc 2+ keeps the protagonist's core progression hook active.
