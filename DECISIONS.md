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
One subscription agent writes for the project (`agent codex|claude[:model[:effort]]`), defaulting
to Codex. Close third person, past tense. Calls run through `transport.send` from an empty temp
directory outside git (`canary` pins each CLI). `--DANGER-API-USE` routes one command to the API.

## 2026-11-28 commercial-litrpg-redesign
Audit against top industry LitRPG/Isekai/Progression Fantasy (Primal Hunter, Defiance of the Fall,
Path of Ascension, Randidly Ghosthound, Sky Pride, Chaotic Craftsman, Top-30 RoyalRoad) showed the
old 1,500-word / 701-word-prompt / no-craft-clauses rebuild produced clipped 6-word sentences,
8-word paragraphs (0% >=50w), grim utility premises, and mangled dialogue em-dashes. Redesign:
- Expanded Series Bible (<=2,200w) with Blurb, Protagonist & Voice, Hook & Progression Engine,
  System & Mechanics, World/Scale/Mystery, Cast, and a 6-chapter Opening Arc roadmap.
- RoyalRoad chapter target raised to 2,400 words default (1,000-4,000 allowed; MAX_REQUEST 80k).
- 3-stage chapter loop: `plan` (2-5 scenes, arc beat, progression cadence) -> `draft` (plainspoken
  web-serial craft, breathable 35-85w paragraphs, new speaker = new paragraph, warm contractions,
  buildcraft payoff) -> `polish` (line/developmental pass fed by Top-15 RR rhythm diagnostics +
  `state.md` continuity, guarded by hard checks; `--no-polish` optional).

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
rises still land. Verified across 7 subgenres (`slot-v3` 6ch, `dungeon-v3` 8ch, `regressor-v3` 6ch,
`healer-v3` 2ch, `isekai-v3`, `cultivation-v3`, `hunter-62sol` — 29 chapters / ~73k words): Waves
3-7 added anti-crutch detection, grounded combat/banter pacing, gender-neutral prompts, 20-80w
paragraphs, post-ch06 Arc 2 guidance, natural reflective clauses, card-scoped skill-rank rises, and
tight `sheet` card/Start/notice boundaries. `healer-v3` hit Prose-33 RMS 0.71 / Mean |z| 0.59 (every
prose feature within ±1.5 SD), `regressor-v3` (6ch) 0.76 / 0.58, and `dungeon-v3` (8ch) All-34 0.84
/ 0.66, all beating Top-30 RoyalRoad's real median (0.88 / 0.69) vs old `slot` (1.81 / 1.49).
