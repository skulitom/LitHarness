<img src="docs/banner.jpg" width="100%" alt="LitHarness: a constellation dragon rising from an open book in a workshop of one-eyed archive creatures">

# LitHarness

LitHarness writes commercial-grade LitRPG, Isekai, and Progression Fantasy serial chapters from a
short brief. A **pitch** call creates a full series bible (blurb, protagonist & close-third voice,
hook & progression engine, System & starting sheet, world/scale/mystery, cast, and a 6-chapter
Opening Arc). Each ~2,400-word RoyalRoad chapter then runs three receipted calls: **plan**
(arc-aware scenes, continuity state, and progression cadence), **draft** (flowing web-serial prose),
and **polish** (line & developmental edit guided by Top-15 RoyalRoad rhythm/voice diagnostics and
continuity state). Code owns the character sheet: `[Label: value]` status lines printed on the page
update `sheet.txt` while Skill/Item cards are parsed separately so they never corrupt hero stats.

Everything is plain files and Python 3.11+ standard library only—no database, queue, or external
dependencies beyond a signed-in agent CLI (Codex, Antigravity `agy`, or Claude Code). From chapter 3 on, long-context
recall uses local Ollama `embeddinggemma-2:270m` when available and automatically falls back to
stdlib TF-IDF cosine similarity offline.

The legacy incumbent lives at tag `legacy/incumbent-2026-09-27` and branch `legacy/main`; design
history is in [LEARNINGS.md](LEARNINGS.md) and [DECISIONS.md](DECISIONS.md).

## Verbs (`python -m litharness VERB`)

| Verb | Does | Calls |
|---|---|---|
| `new SLUG --brief FILE [--words 2400] [--DANGER-API-USE]` (1000-4000) | creates the serial and draws the series bible + start sheet | 1 (up to 3) |
| `next SLUG [-n K] [--no-polish] [--DANGER-API-USE]` (K up to 10) | plan, draft, polish, checks, sheet replay, report per chapter | 3 each (2 with `--no-polish`) |
| `agent [codex\|claude\|agy]` | shows, or switches, the project's writing agent | 0 |
| `status [SLUG]` | chapters, words, failing checks, tokens, hand edits, locks, agent | 0 |
| `redraw SLUG --from N` | moves chapter N and later to `attempts/<utc>/` (0: pitch too) | 0 |
| `check FILE [--stage pitch\|plan\|chapter] [--serial SLUG]` | every deterministic check and craft profile on any text | 0 |
| `canary [AGENT]` | live isolation canary; pins that agent's CLI version | 1 small |

Resuming means re-running the same command: finished calls are adopted from their SHA-256 receipts
and never bought twice. Exit codes: 0 done, 1 needs attention, 2 fault.

```powershell
python -m litharness agent codex                  # subscription CLI; holds until switched
python -m litharness canary                       # once per agent, and after every CLI upgrade
python -m litharness new slot-v2 --brief briefs/slot.txt
python -m litharness next slot-v2 -n 3
python -m litharness status slot-v2
```

**One agent writes for the project**, Codex, Antigravity (`agy`), or Claude Code, switched via `agent` (optionally with
`:model:effort`, e.g. `agent agy:gemini-4-neon:medium` or `agent codex:gpt-6.2-sol:medium`). **`--DANGER-API-USE`** routes one command
to the Anthropic Messages API (`claude-haiku-5-5`), billed to `$LITHARNESS_HOME/anthropic-api-key`.

Hard checks (`leak`, `person`, `rise`, `fields`, `pitch-shape`, `plan-shape`, `length`) redraw at
most 3 times per input set. After any chapter without a numeric/rank sheet rise, the next chapter's
plan requires a concrete tracked sheet progression (Level, Rank, Attribute Points, pool max, or
skill count) so LitRPG momentum never stalls.

## Data

Serials live in `$LITHARNESS_HOME/serials/<slug>/` (default `~/LitHarness-data`), outside every git
tree: `serial.json`, `brief.md`, `manifest.json`, `ch00/` (`bible.md`, `sheet.txt`) and `chNN/`
(`state.md`, `plan.md`, `final.md`, `draft.md`, `chapter.md`, `sheet.txt`, `report.md`, plus
`recall.md` from ch03 and rolling 6-chapter `arc.md` roadmaps from ch07/ch13/...). Every call keeps its prompt, system prompt, events, stderr, output, and
receipt under `chNN/calls/`. Nothing is deleted.

## Genre Census, Pitch Draws & Book Arena

- `python bench.py baseline SLUG` benchmarks every chapter against 182 RoyalRoad LitRPG titles
  (1,000+ followers) at the same chapter number, with zero model calls.
- `python draws.py approve` / `python draws.py run --agent codex` evaluates pitch pass rates across
  approved briefs.
- `python arena.py run --name CUP --books A,B,C [--control A] [--judges ...]` runs blinded,
  order-swapped cross-agent book competitions and writes Bradley-Terry Elo leaderboards with bias
  and shuffled-control calibration to `$LITHARNESS_HOME/evals/arena/<CUP>/leaderboard.md`.
- `python tuner.py init|polish-step|step|promote|best --name RUN` runs a 3-tier hierarchical
  contextual REINFORCE RL controller: fast per-chapter/beat polish tuning (`polish-step`),
  arc-level tuning vs frozen Arena anchors (`step`), and full-book cup promotion feedback (`promote`)
  under `$LITHARNESS_HOME/evals/tuner/<RUN>/`.
- `python export_hf.py [--min-chapters 12]` stages a leak-checked Hugging Face dataset bundle
  (generated novels, chapters, Arena cups/matches, and RL traces; zero third-party prose) under
  `$LITHARNESS_HOME/exports/hf/`.

## Tests

`python -m unittest -q`: serial, stdlib-only, fast (~6-8s), no test spawns a model CLI.
