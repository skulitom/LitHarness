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

## 2026-11-29 v3-voice-anti-attractor-and-cards
Lexical and 34-feature forensics against Top-30 RoyalRoad exposed a `gpt-6.1-sol` safety-gantry /
`beneath`/`beside` clone attractor and card-line leaks into `sheet.txt`. Switched Codex default to
`gpt-6.2-sol` (with Windows native fallback in `transport.py`); sharpened `PITCH`/`DRAFT`/`POLISH`
for bold protagonists, plainspoken storytelling, questioning thought, varied sentence openings and
20-60w paragraphs, anti-attractor naming, and no verbatim bible voice-simile echoes. Added `tells`
diagnostics (`start_article`, `ly_1k`, `quest_1k`, `spatial_1k`, `glue_1k`, `word_len`,
`multi_speaker`) and split `sheet.fields()` into `ENTITY_CARD` vs `ITEM_CARD` plus Ladder-jump
guards so enemy appraisals and Skill/Item cards never corrupt hero stats while post-card `[Level:]`
rises still land. Verified across 8 subgenres (`slot-v3` 6ch, `dungeon-v3` 8ch, `regressor-v3` 6ch,
`healer-v3` 2ch, `cyber-v3` 2ch, `isekai-v3`, `cultivation-v3`, `hunter-62sol` — 31 chapters /
~78k words): Waves 3-8 added anti-crutch detection, grounded banter pacing, gender-neutral prompts,
`Current draft rhythm:` polish anchoring (zero paragraph bloat), post-ch06 Arc 2 guidance, natural
reflective clauses, card-scoped skill-rank rises, and suffix-generalized `sheet.is_notice()`. All
v3+ serials beat Top-30 RoyalRoad's real Prose-33 median (0.89 / 0.69), down to `healer-v3`
0.71 / 0.59, `regressor-v3` 0.76 / 0.58, `dungeon-v3` 0.78 / 0.62, and `cyber-v3` 0.79 / 0.69.

## 2026-11-29 rr3-richness-calibration-and-transport
Apples-to-apples ML audit against 71 real 3rd-person Top-50 RoyalRoad chapters (plus Primal Hunter,
Defiance of the Fall, and Randidly Ghosthound) showed Wave 3-8 `gpt-6.2-sol` prose had drifted
overly minimalist (`word_len 4.12` vs `4.49`, `comma 37.6/1k` vs `57.4/1k`, `ly_1k 7.3` vs `15.5`)
with narrow cross-book voice diversity. Updated `PITCH`/`DRAFT`/`POLISH` for distinct brief-tailored
registers, richer sensory/tactical diction, layered multi-clause 20-35w sentences, and natural
commas/em-dashes/ellipses; fixed `tells._SENTENCE` ellipsis splitting (`...` + lowercase stays one
sentence) and calibrated `tells.diagnose()` thresholds against real RR3 bestsellers. Hardened
`transport.py` to surface provider JSON/stderr failures and raise non-retryable `ValueError` on
usage-limit/quota/auth errors, fixed annotated rank-jump checks in `sheet.replay()`, and pruned
stale `manifest["files"]` entries in `serial.redraw()`.

## 2026-11-29 shatter-prop-attractor-and-event-notices
Cross-genre forensics across 30 chapters (7 genres) vs 71 Top-50 RR3 chapters exposed a cramped
hardware/limb attractor (`rail`/`brass`/`shelf`/`heel`/`thumb`/`ribs`/`gap`/`strip`/`seam`/`sideways`/
`hauled`: med 7.73/1k vs RR3 0.00/1k) and repetitive door-knock hooks. Added `prop_1k` (>3.5/1k, 0/71
RR3 FP), zoomed prompts out to magic/world wonder, and added event suffixes to `sheet.NOTICE_SUFFIX`.

## 2026-11-30 antigravity-agy-backend
Added Antigravity CLI (`agy`, default `gemini-4-neon`, effort `medium`) in `transport.py` with
stream-json I/O, strict tool/credit isolation (`useG1Credits=false`), `input_tokens + cache_read_tokens`
accounting, Windows `_tempdir()` cleanup, and `canary agy` version pinning.

## 2026-12-01 multi-genre-neon-codex-parity-and-arena
Verified across 330+ chapters, both backends, and 9/9 genres: 148/148 consecutive draw-1 stages
across four 12ch 2-arc serials (`healer-neon`, `regressor-neon`, `cyber-neon`, `cultivation-v86-codex`)
plus `slot-v84` 24ch/109k and `owen-arcade-v96` 6ch -> 90/90 `surface 0/3`, Prose-30 med RMS `0.72-0.77`
vs RR3 `1.30` (p25 `0.97`). Hardened `sheet.py` (gear/consume/bind exits, `Current`/`Max` aliases,
rank arrows after victory banners, leaderboard/timer/recommended filters, anchored `ladder`),
`checks.py` (overcharge pools, 2500w bible cap), `recall.py` (stub merge), `tells.py` (scaled `comma`/`contr`,
number-stop `echo`, precise `chained_and`, sentence-start `plain_s`), and `prompts.py` (diversity refresh).
Added `arena.py` (blinded, order-swapped, cross-family Bradley-Terry Elo + shuffled coherence control):
`cup-01` (60 calls) hit 87-93% consistency, 43-53% Slot-A neutrality, and 100% control detection, ranking
`cultivation-v86-codex` (1939) > `healer-neon` (1606) > `regressor-neon` (1535) > `cyber-neon` (1465) >
`slot-v84` (1394) > shuffled (1061) and motivating Wave 99's felt-cost buildcraft & sharp-rival rules.
