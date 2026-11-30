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
Cross-genre n-gram forensics across 30 Wave 3-8 chapters (7 genres) vs 71 real Top-50 RR3 chapters
exposed a `gpt-6.2-sol` cramped hardware/limb attractor (`rail`, `brass`, `shelf`, `heel`, `thumb`,
`ribs`, `gap`, `strip`, `seam`, `sideways`, `hauled`: median 7.73/1k, p10 4.77/1k vs RR3 median 0.00/1k,
max 1.37/1k) paired with 7-20x under-use of `magic`, `aura`, `world`, `mind`, `body`, `eyes`, and `voice`,
plus repetitive door-knock cliffhangers. Added `prop_1k` (>3.5/1k, 0/71 RR3 false positives) in `tells.py`,
updated `PITCH`/`PLAN`/`DRAFT`/`POLISH` to zoom out into magical/world sensory wonder and varied chapter
hooks, and added past-participle event suffixes (`anchored`/`cleared`/`claimed`/`completed`/`resolved`)
to `sheet.NOTICE_SUFFIX` (7/7 genres / 30/30 chapters spotless on replay).

## 2026-11-30 antigravity-agy-backend
Added Antigravity CLI (`agy`, default `gemini-4-neon`, effort `medium`) in `transport.py` via
`--input-format stream-json --output-format stream-json --disable-slash-commands`, strict tool/credit
isolation (`useG1Credits=false`), zero-tool verification, `input_tokens + cache_read_tokens` accounting,
Windows `_tempdir()` cleanup (`mkdtemp` + `shutil.rmtree`), and `canary agy` pinning.

## 2026-11-30 agy-calibration-and-sheet-deltas
Verified across all 8 briefs (36 chapters, including full 6-8ch arcs `hunter-agy`, `slot-hyd`,
`regressor-agy`) on `agy` (`gemini-4-neon`, `gemini-4-hydrogen`) and `codex:gpt-6.2-sol` (`hunter-v4`,
`isekai-v4`). Added arrow (`16 -> 18`), `+N` delta, and greedy `[Level Up! ... -> Level N]` parsing,
`KILL_BANNER`/`Title Unlocked` exits, `Durability` + change/milestone notice suffixes, `**bold**`
stripping, 2.5x chapter ceiling, 18-word `hype_1k` (`25 -> 0.0-1.1`), `but_1k` (`0.2 -> 2.7`),
`dash_1k` (`p90=4.5`), true contractions, bare-noun similes (`>4.8`), and Gemini name anti-attractor.
Style-33 LOO `d'` vs Top-50 RR3 dropped from `4.05` (Wave 3-8) to `1.48` (`agy`) and `0.52` (`codex`).
