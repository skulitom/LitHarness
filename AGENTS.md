# Working in LitHarness

LitHarness writes LitRPG, Isekai, and Progression Fantasy serial chapters from a short brief. The
runtime is `litharness/`: stdlib-only Python, agent CLIs spawned only by `litharness/transport.py`,
data in plain files under `$LITHARNESS_HOME`. [README.md](README.md) has the verbs;
[LEARNINGS.md](LEARNINGS.md) and [DECISIONS.md](DECISIONS.md) record the design lessons and choices.
The legacy incumbent lives at tag `legacy/incumbent-2026-09-27` and branch `legacy/main`; never
bring its files back to main.

One agent (Codex, Antigravity `agy`, or Claude Code) writes for the project, switched via `python -m litharness agent`.
Use subscription quota (prefer Codex) rather than `--DANGER-API-USE` unless explicitly authorized.
From chapter 3 on, `litharness/recall.py` retrieves relevant earlier passages via local Ollama
`embeddinggemma-2:270m` with an automatic stdlib TF-IDF cosine fallback offline.

## Chapter Pipeline

1. **Pitch (`new`)**: 1 call writes a series bible (Blurb, Protagonist & Voice, Hook & Progression
   Engine, System & Mechanics with `Ladder:` and `Start:`, World/Scale/Mystery, Cast, and 6-chapter
   Opening Arc) plus `ch00/sheet.txt`.
2. **Plan (`next`)**: 1 call produces `=== STATE ===` (Where, Held, Skills & Build, Open, So far)
   and `=== PLAN ===` (Title, Arc Beat, 2-5 Scenes, Progression with `Rise:`, People, Ending).
   After any chapter without a tracked numeric/rank sheet rise, the next plan requires one.
3. **Draft (`next`)**: 1 call writes the chapter (~2,400 words default, close third person, past
   tense) saved to `final.md` and normalized to `draft.md`.
4. **Polish (`next`, skip with `--no-polish`)**: 1 line/developmental edit pass fed by Voice/Hook/
   System reference, `sheet.txt`, `state.md`, `plan.md`, and Top-15 RoyalRoad rhythm/voice
   diagnostics (`tells.diagnose()`), guarded by the same hard checks before writing `chapter.md`.
5. **Sheet & Report**: Code replays `[Label: value]` status lines into `sheet.txt` (skipping
   Skill/Item card blocks) and writes `report.md` with rhythm/voice benchmarks and polish deltas.

## Budgets (enforced by `tests/test_guards.py`)

- `litharness/*.py` at most 2,200 physical lines total; any `.py` at most 400 (300 for `bench.py`);
  prompts at most 2,000 words; tests at most the runtime's lines; no section sign in any `.py`.
- Imports are stdlib or `litharness`; only `transport.py` imports `subprocess`.
- Docs capped by line count: README 120, AGENTS 100, CLAUDE 40, LEARNINGS 150, DECISIONS 100,
  `reads/CHECKLIST.md` 60, each `reads/NN.md` 60. Rewrite stale docs in place.
- Spend: at most 3 draws per stage per input set, 2 transport retries, requests over 80,000
  characters refused, at most 10 chapters per `next`.
- Third-party prose never enters git (`test_tracked` verifies against `book-library` and `shelf`).

## Tests & Benchmarking

- `python -m unittest -q`: serial, stdlib-only, fast (<15s), never spawns a model CLI.
- `python bench.py baseline SLUG`: code-only genre census against 182 RoyalRoad LitRPG titles.

## Git

Work on a topic branch, land with `--ff-only` on `main`. `legacy/*` refs are permanent. Never
`--force`, never `git clean`, never delete another session's branch or worktree.
