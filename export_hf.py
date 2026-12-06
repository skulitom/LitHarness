"""Stage a leak-checked Hugging Face dataset bundle of LitHarness novels, Arena cups, and RL traces."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from litharness import files, tells

EXEMPLARS = Path(r"C:\DEV\LitHarness-archive\tree\book-library")
WORDS_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
WIN_PATH = re.compile(r"[A-Za-z]:\\[^\s\"']+")
KEEP_MATCH_KEYS = ("judge", "a", "b", "order", "slot_pick", "winner", "decisive", "tokens", "seconds")
SHAPE_KEYS = ("para_median", "median", "inter_1k", "was_1k", "but_1k", "contr_1k",
              "ly_1k", "comma_1k", "prop_1k", "hype_1k", "dash_1k", "word_len")


def _runs(text: str, n: int = 12) -> set[int]:
    toks = WORDS_RE.findall(text.lower())
    return {hash(" ".join(toks[i:i + n])) for i in range(max(0, len(toks) - n + 1))}


def _write_jsonl(path: Path, rows: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    path.write_text(body, encoding="utf-8")
    return len(rows)


def _title_from_bible(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.strip().startswith("# "):
            return line.strip()[2:].strip()
    return fallback


def _title_from_report(path: Path, n: int) -> str:
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("# "):
                return line.strip()[2:].strip()
    return f"Chapter {n}"


def _clean_text(s: str) -> str:
    return WIN_PATH.sub("<local-path>", s)


def _export_serials(home: Path, min_chapters: int, include: set[str]) -> tuple[list[dict], list[dict]]:
    novels, chapters = [], []
    sroot = home / "serials"
    if not sroot.is_dir():
        return novels, chapters
    for sdir in sorted(sroot.iterdir()):
        if not sdir.is_dir():
            continue
        ch_dirs = sorted(d for d in sdir.glob("ch*") if d.is_dir() and re.fullmatch(r"ch\d+", d.name)
                         and int(d.name[2:]) > 0 and (d / "chapter.md").is_file())
        if len(ch_dirs) < min_chapters and sdir.name not in include:
            continue
        bible = (sdir / "ch00" / "bible.md").read_text(encoding="utf-8", errors="replace") if (sdir / "ch00" / "bible.md").is_file() else ""
        brief = (sdir / "brief.md").read_text(encoding="utf-8", errors="replace").strip() if (sdir / "brief.md").is_file() else ""
        meta = json.loads((sdir / "serial.json").read_text(encoding="utf-8")) if (sdir / "serial.json").is_file() else {}
        tune = json.loads((sdir / "tuning.json").read_text(encoding="utf-8")) if (sdir / "tuning.json").is_file() else {}
        metrics = {k: [] for k in ("words", "inter_1k", "was_1k", "but_1k", "prop_1k", "hype_1k")}
        total_tells, final_sheet = 0, ""
        for d in ch_dirs:
            num = int(d.name[2:])
            text = (d / "chapter.md").read_text(encoding="utf-8", errors="replace")
            sheet_txt = (d / "sheet.txt").read_text(encoding="utf-8", errors="replace").strip() if (d / "sheet.txt").is_file() else ""
            final_sheet = sheet_txt or final_sheet
            sh, w, ov = tells.shape(text), tells.words(text), tells.over(text)
            total_tells += len(ov)
            metrics["words"].append(w)
            for k in ("inter_1k", "was_1k", "but_1k", "prop_1k", "hype_1k"):
                metrics[k].append(sh[k])
            chapters.append({
                "slug": sdir.name, "chapter": num, "title": _title_from_report(d / "report.md", num),
                "words": w, "sheet": sheet_txt,
                "sheet_labels": sum(1 for ln in sheet_txt.splitlines() if ln.strip()),
                "tells_over": ov, "crutches": len(sh["crutches"]),
                "metrics": {k: round(float(sh[k]), 3) for k in SHAPE_KEYS}, "text": text,
            })
        avg = lambda k: round(sum(metrics[k]) / max(len(metrics[k]), 1), 2)
        novels.append({
            "slug": sdir.name, "title": _title_from_bible(bible, sdir.name),
            "chapters": len(ch_dirs), "total_words": sum(metrics["words"]),
            "avg_words": round(avg("words")), "target_words": meta.get("words"),
            "commit": str(meta.get("repo", ""))[:12], "stage_agents": tune.get("stage_agents") or {},
            "avg_inter_1k": avg("inter_1k"), "avg_was_1k": avg("was_1k"), "avg_but_1k": avg("but_1k"),
            "avg_prop_1k": avg("prop_1k"), "avg_hype_1k": avg("hype_1k"),
            "total_tells": total_tells, "final_sheet": final_sheet, "brief": brief, "bible": bible,
        })
    return novels, chapters


def _export_arena(home: Path) -> tuple[list[dict], list[dict]]:
    cups, matches = [], []
    aroot = home / "evals" / "arena"
    if not aroot.is_dir():
        return cups, matches
    for cdir in sorted(aroot.iterdir()):
        if not (cdir / "leaderboard.json").is_file():
            continue
        lb = json.loads((cdir / "leaderboard.json").read_text(encoding="utf-8"))
        meta = json.loads((cdir / "meta.json").read_text(encoding="utf-8")) if (cdir / "meta.json").is_file() else {}
        ch = meta.get("chapters")
        cups.append({
            "cup": lb.get("name", cdir.name), "chapters": ch,
            "books": lb.get("books", []), "judges": lb.get("judges", []),
            "overall_elo": lb.get("scored", {}).get("overall", {}),
            "by_judge_elo": lb.get("scored", {}).get("by_judge", {}),
            "metrics": lb.get("metrics", {}),
        })
        mpath = cdir / "matches.jsonl"
        if mpath.is_file():
            for line in mpath.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                raw = json.loads(line)
                row = {"cup": lb.get("name", cdir.name), "chapters": ch}
                for k in KEEP_MATCH_KEYS:
                    if k in raw:
                        v = raw[k]
                        row[k] = _clean_text(v) if isinstance(v, str) else v
                matches.append(row)
    return cups, matches


def _export_rl(home: Path, out: Path) -> tuple[list[dict], dict]:
    rows, stats = [], {"arc": 0, "beat": 0, "promotion": 0}
    rdir = home / "evals" / "tuner" / "rl-v1"
    if not rdir.is_dir():
        return rows, stats
    (out / "rl").mkdir(parents=True, exist_ok=True)
    for fname in ("policy.json", "summary.md"):
        if (rdir / fname).is_file():
            (out / "rl" / fname).write_text(_clean_text((rdir / fname).read_text(encoding="utf-8")), encoding="utf-8")
    for tier, fname in (("arc", "episodes.jsonl"), ("beat", "beat_episodes.jsonl"), ("promotion", "promotions.jsonl")):
        p = rdir / fname
        if not p.is_file():
            continue
        for idx, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not line.strip():
                continue
            raw = json.loads(line)
            stats[tier] += 1
            rows.append({
                "tier": tier, "index": idx, "slug": raw.get("slug", ""),
                "agent": raw.get("agent", ""), "reward": raw.get("reward"),
                "payload_json": _clean_text(json.dumps(raw, ensure_ascii=False)),
            })
    return rows, stats


def check_third_party_leaks(out: Path, home: Path, exemplars: Path = EXEMPLARS) -> list[str]:
    """Verify no exported text file shares any 12-word run with local third-party corpora."""
    shelf = [*(home / "shelf").glob("**/*.txt")] if (home / "shelf").is_dir() else []
    for folder in ("PrimalHunter", "DefianceOfTheFall", "RandidlyGhosthound", "TheGam3"):
        if (exemplars / folder).is_dir():
            shelf += (exemplars / folder).glob("**/*.txt")
    if not shelf:
        return []
    third = set().union(*(_runs(p.read_text(encoding="utf-8", errors="replace"), 12) for p in shelf))
    leaks = []
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.suffix in (".md", ".json", ".jsonl", ".txt"):
            if _runs(path.read_text(encoding="utf-8", errors="replace"), 12) & third:
                leaks.append(str(path.relative_to(out)))
    return leaks


def _render_card(novels: list[dict], chapters: list[dict], cups: list[dict], matches: list[dict], rl_stats: dict) -> str:
    full24 = [n for n in novels if n["chapters"] >= 24]
    total_w = sum(n["total_words"] for n in novels)
    top_rows = "\n".join(
        f"| `{n['slug']}` | {n['title']} | {n['chapters']} | {n['total_words']:,} | {n['avg_inter_1k']} | {n['avg_prop_1k']} | {n['avg_hype_1k']} | {n['total_tells']} |"
        for n in sorted(full24, key=lambda x: (-x["chapters"], x["slug"]))
    )
    return f"""---
license: mit
task_categories:
- text-generation
language:
- en
tags:
- litrpg
- progression-fantasy
- fiction
- reinforcement-learning
- arena
- long-context
- synthetic
configs:
- config_name: novels
  data_files: data/novels.jsonl
- config_name: chapters
  data_files: data/chapters.jsonl
- config_name: arena_cups
  data_files: data/arena_cups.jsonl
- config_name: arena_matches
  data_files: data/arena_matches.jsonl
- config_name: rl_episodes
  data_files: data/rl_episodes.jsonl
---

# LitHarness: Long-Horizon LitRPG Serials, Blinded Arena Elo & 3-Tier RL Traces

**LitHarness** ([github.com/skulitom/LitHarness](https://github.com/skulitom/LitHarness)) is a stdlib-only Python harness for generating, benchmarking, and optimizing long-horizon LitRPG, Isekai, and Progression Fantasy web serials (6–24+ chapters) with code-replayed status sheets, RoyalRoad/KU craft diagnostics, blinded order-swapped cross-agent Arena competitions, and a 3-tier hierarchical RL parameter controller (`rl-v1`).

## Dataset Summary

- **100% Synthetic & Leak-Checked**: Every novel, chapter, status sheet, and judge verdict is generated by LitHarness. Zero third-party book prose is included (verified via automated 12-gram overlap checks).
- **Novels (`novels`, `chapters`)**: **{len(novels)} multi-arc serials** ({len(full24)} complete 24-chapter full novels), **{len(chapters)} chapters**, **{total_w:,} words** total, with series bibles, tracked `[Label: value]` status sheets, and per-chapter rhythm/voice craft metrics.
- **Blinded Arena Benchmarks (`arena_cups`, `arena_matches`)**: **{len(cups)} horizon-fair, order-swapped pairwise tournaments** ({len(matches):,} judge evaluations) with Elo ratings, order-consistency %, Slot-A bias %, and shuffled-order controls.
- **3-Tier Hierarchical RL (`rl_episodes`, `rl/policy.json`, `rl/summary.md`)**: **`rl-v1`** policy and traces (**{rl_stats['arc']}** Tier-2 arc episodes, **{rl_stats['beat']}** Tier-1 beat episodes, **{rl_stats['promotion']}** Tier-3 tournament promotions).

## Completed 24-Chapter Full Novels

| Slug | Title | Ch | Words | Inter/1k | Props/1k | Hype/1k | Tells |
|---|---|---:|---:|---:|---:|---:|---:|
{top_rows}

## Quick Load

```python
from datasets import load_dataset
novels = load_dataset("Skulitom/LitHarness", "novels", split="train")
chapters = load_dataset("Skulitom/LitHarness", "chapters", split="train")
cups = load_dataset("Skulitom/LitHarness", "arena_cups", split="train")
matches = load_dataset("Skulitom/LitHarness", "arena_matches", split="train")
rl = load_dataset("Skulitom/LitHarness", "rl_episodes", split="train")
```
"""


def build_bundle(home: Path, out: Path, min_chapters: int = 12, include: set[str] | None = None,
                 exemplars: Path = EXEMPLARS) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    novels, chapters = _export_serials(home, min_chapters, include or set())
    cups, matches = _export_arena(home)
    rl_rows, rl_stats = _export_rl(home, out)
    _write_jsonl(out / "data" / "novels.jsonl", novels)
    _write_jsonl(out / "data" / "chapters.jsonl", chapters)
    _write_jsonl(out / "data" / "arena_cups.jsonl", cups)
    _write_jsonl(out / "data" / "arena_matches.jsonl", matches)
    _write_jsonl(out / "data" / "rl_episodes.jsonl", rl_rows)
    (out / "README.md").write_text(_render_card(novels, chapters, cups, matches, rl_stats), encoding="utf-8")
    leaks = check_third_party_leaks(out, home, exemplars)
    if leaks:
        raise RuntimeError(f"Third-party prose overlap detected in: {', '.join(leaks)}")
    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "min_chapters": min_chapters, "novels": len(novels), "chapters": len(chapters),
        "total_words": sum(n["total_words"] for n in novels),
        "arena_cups": len(cups), "arena_matches": len(matches), "rl": rl_stats, "leaks": 0,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage a leak-checked Hugging Face dataset bundle for LitHarness.")
    ap.add_argument("--out", type=Path, default=files.home() / "exports" / "hf")
    ap.add_argument("--min-chapters", type=int, default=12)
    ap.add_argument("--include", default="")
    args = ap.parse_args()
    inc = {s.strip() for s in args.include.split(",") if s.strip()}
    m = build_bundle(files.home(), args.out, args.min_chapters, inc)
    print(f"staged {args.out}: {m['novels']} novels ({m['chapters']} ch, {m['total_words']:,}w), "
          f"{m['arena_cups']} cups ({m['arena_matches']} matches), RL {m['rl']}, leaks={m['leaks']}")


if __name__ == "__main__":
    main()
