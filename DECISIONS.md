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
Built `arena.py` (blinded, order-swapped, cross-family Bradley-Terry Elo, 55/45 head+tail trimming, bias &
shuffled-control calibration; 80-100% consistency, 100% control beat) and `tuner.py` (3-tier hierarchical
contextual REINFORCE: Tier-1 `polish-step` beat RL, Tier-2 `step` Arc RL, Tier-3 `promote` championship feedback,
beat-merged `tuning.json`). Hardened `sheet.py` (trial/quest cards & exits, middle-label `cost`/`award`),
`tells.py` (`chained_and`, `the_way`), `prompts.py` (2-scene budgets, tight 5-15/20-100 stats), and `serial.py`.
RL-tuned `cultivation-v109-rl` won 4 straight titles (`cup-07`..`cup-10`, up to 2002 Elo); held-out `isekai-v114-rl`
hit 1727 Elo; hybrid `hybrid-v118-rl` (`agy` pitch/plan + `codex` draft/beat-polish) hit 1637 Elo.

## 2026-12-02 24ch-novel-3tier-rl-and-cup20-parity
Extended `cultivation-v109-rl` to 24ch (55,565w, 72/72 draw-1, 24/24 RR band, 13 straight Arena titles) alongside
12ch RL serials `regressor-v119-rl`, `cyber-v119-rl`, and `cultivation-v125-rl` (tied #1 in `cup-20` at 1552 Elo,
undefeated 1720 on `codex`). Converged 3-tier `rl-v1` (`arc=11, beat=33, promo=3`); `healer-v123-rl` hit 1554 Elo
(`+536` over `healer-v104-neon` in `cup-16`); tight pure-`agy` `cultivation-v125-neon` (`--words 1500`) beat
`cultivation-neon` 3-1 (`cup-19`). Waves 120-128 encoded adaptive rivals, compounding Ch 6/12 Rank/cap-raising
finales, Codex name guards, `sheet.py` notice suffixes, and `checks.py` skill-card / Ch 1 `Start:` matchers.

## 2026-12-03 horizon-fair-arena-rl-hybrid-and-triple-crown
Wave 129 fixed `arena.py` `dossier()` (`cup-22`..`cup-84`, 100% control beat). Waves 130-168 hardened `sheet.py`,
`checks.py`, `tells.py`, `serial.py`, `prompts.py`, and `export_hf.py` (`Skulitom/LitHarness`). `healer-v163-neon`
won the pure-`agy` 6/12/18/24ch Grand Slam & placed #3 (`1500`, 5-5) vs 5 `codex:high` 24ch novels (`cup-80`).

## 2026-12-07 polish-compression-tells-and-voice
Waves 169-191 tightened bloated-draft `polish` compression (`trim_cap`), retry feedback, and `not trim` gating;
cut `POLISH` reward-hacking tells (`He/She knew`, `wasn't/didn't X, but Y`, `while ... was -ing`, `didn't wait`)
and `gemini-4-neon` speech-tag/stage attractors; hardened `sheet.py`. `regressor-v187-neon` went 5-0-0 (`cup-132`)
and solo #2 (`1547`, 3-0-2) vs 5 `codex:high` 24ch RL novels (`cup-128`).

## 2026-12-30 waves-192-to-285-5.18m-words-83-novels
Waves 192-285 built Multi-Arc Planning (`ARC` ch 7/13/19, 5+ tier Ladders, 4-arc cost-countdown ~50/20/8/0
keeping class active/warmth/Book-2 drive with zero immunity/buff softening, live-crisis Ch 24 openings—no
standoffs—with decisive closure, no spoken stat callouts/sensory slips/free Rank refills), 5ch Arena sampling, clean named-zone prose
(`momentum` **`0.00/1k`**, `steamsplice`/`loadshift` **`0.05/1k`**, `spansplice` **`0.08/1k`**, `prochack` **`0.09/1k`**), `sheet.py` card/notice/dash-gloss/leverage/authority/deducted exits,
relatable human protagonists + relatability in `arena.py`, and `--words 1850` RoyalRoad-length serials. Surpassed
**5.18M published words** (**83 full 24ch novels**, 99 serials, **2,197 ch**, **5,184,495w**, **350 cups / 12,682 matches**,
`leaks=0`): **NEW SOLO `#1` `prochack` (`1781`, swept `phasemech` `2-0`, 47/48 RR)**, `#2 phasemech` (`1664`), `#3 rephack` (`1664`), `#4 cooldown` (`216-0` 6ch), **28 straight `10-0` (`280-0`!) RL Gauntlets**.
