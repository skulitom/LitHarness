"""Hierarchical 3-tier contextual RL controller (Linear-Gaussian + Softmax REINFORCE) for LitHarness.

Tier 1 (`polish-step`): fast per-chapter/beat RL over trim, rhythm, voice & polish effort vs baseline.
Tier 2 (`step`): arc-level RL over target_words, scenes, cost_mode & stage effort vs Arena anchors.
Tier 3 (`promote`): sparse book/championship RL feedback from full 6-24ch Arena cups.
"""
from __future__ import annotations

import argparse, contextlib, importlib, json, math, os, random, re
from pathlib import Path

from litharness import checks, files, prompts, serial, sheet, tells, transport

CTX_DIM, BEAT_DIM = 4, 7  # Arc: [1, agy, codex, long_brief]; Beat: [1, agy, codex, opening, middle, climax, bloated]
CONT_SPECS = {
    "target_words": (1300.0, 2800.0, 2200.0, 260.0, 80.0), "trim_lo": (0.55, 0.82, 0.66, 0.07, 0.025),
    "was_floor": (14.0, 21.0, 19.0, 1.8, 0.6), "but_floor": (3.5, 5.5, 4.2, 0.55, 0.2),
    "comma_floor": (42.0, 54.0, 46.5, 3.0, 1.0), "hype_cap": (3.0, 6.5, 4.5, 0.9, 0.3),
}
BEAT_SPECS = {k: CONT_SPECS[k] for k in ("trim_lo", "was_floor", "but_floor", "comma_floor", "hype_cap")}
DISC_BASE = {"scenes": ("2-strict", "2-flex"), "voice_mode": ("restrained-subtext", "balanced", "high-heat"),
             "cost_mode": ("high-friction", "balanced"), "effort_mode": ("medium-all", "high-plan-med-rest", "med-plan-high-draft")}
BEAT_DISC = {"voice_mode": ("restrained-subtext", "balanced", "high-heat"),
             "polish_effort": ("medium", "high"), "trim_style": ("surgical", "tight-cut", "punchy-dialogue")}
HYBRID_EFFORTS = (*DISC_BASE["effort_mode"], "codex-draft-agy-polish", "agy-plan-codex-draft")
VOICE_NOTES = {
    "restrained-subtext": "Favor sharp subtext, crisp dialogue, and grounded sensory detail over loud quips or recap.",
    "balanced": "",
    "high-heat": "Lean into vivid sensory heat, sharp emotional urgency, and punchy character banter.",
}
COST_NOTES = {"balanced": "", "high-friction": "Keep resources tight (starting stats 5-12, pools 20-70); every victory must carry visible physical or strategic cost."}
TRIM_NOTES = {"surgical": "", "tight-cut": "Cut redundant modifiers, repeated emotional beats, and stacked sensory clauses aggressively.",
              "punchy-dialogue": "Sharpen character banter and dialogue beats while trimming passive exposition."}
DEF_JUDGES = ["agy:gemini-4-neon:medium", "codex:gpt-6.2-sol:medium"]


def tuner_root(name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        raise ValueError("Tuner name must be lowercase letters, digits, and hyphens")
    return files.home() / "evals" / "tuner" / name


def context(agent: str, brief_text: str = "") -> tuple[list[float], str]:
    fam = transport.resolve(agent)[0]
    return [1.0, 2.0 * float(fam == "agy"), 2.0 * float(fam == "codex"), float(tells.words(brief_text) >= 60)], fam

def beat_context(agent: str, beat: str, bloated: bool = False) -> tuple[list[float], str]:
    fam = transport.resolve(agent)[0]
    return [1.0, 2.0 * float(fam == "agy"), 2.0 * float(fam == "codex"), 2.0 * float(beat == "opening"),
            2.0 * float(beat == "middle"), 2.0 * float(beat == "climax"), float(bloated)], f"{fam}:{beat}"

def _make_sub(specs: dict, disc: dict, dim: int, lr: float) -> dict:
    return {"lr": lr, "step": 0, "baselines": {},
            "cont": {k: {"w": [mu] + [0.0] * (dim - 1), "sigma": sig} for k, (_, _, mu, sig, _) in specs.items()},
            "disc": {k: {"choices": list(opts), "W": [[0.0] * dim for _ in opts]} for k, opts in disc.items()}}

def init_policy(allow_hybrid: bool = False, lr: float = 0.25, seed: int = 42) -> dict:
    disc = {**DISC_BASE, "effort_mode": HYBRID_EFFORTS if allow_hybrid else DISC_BASE["effort_mode"]}
    return {"version": 2, "allow_hybrid": allow_hybrid, "seed": seed, **_make_sub(CONT_SPECS, disc, CTX_DIM, lr),
            "beat": _make_sub(BEAT_SPECS, BEAT_DISC, BEAT_DIM, lr)}


def ensure_beat(policy: dict) -> dict:
    b = policy.get("beat")
    if not b or len(next(iter(b["cont"].values()))["w"]) != BEAT_DIM: policy["beat"] = _make_sub(BEAT_SPECS, BEAT_DISC, BEAT_DIM, policy.get("lr", 0.25))
    return policy["beat"]


def _dot(a: list[float], b: list[float]) -> float: return sum(x * y for x, y in zip(a, b))
def _softmax(logits: list[float]) -> list[float]:
    m = max(logits); ex = [math.exp(max(-20.0, min(20.0, z - m))) for z in logits]; s = sum(ex)
    return [v / s for v in ex]


def sample_action(policy: dict, x: list[float], rng: random.Random | None = None,
                  greedy: bool = False, specs: dict = CONT_SPECS) -> dict:
    rng, act = rng or random.Random(), {"cont": {}, "disc": {}}
    for k, (lo, hi, _, _, _) in specs.items():
        st = policy["cont"][k]
        mu = max(lo, min(hi, _dot(st["w"], x)))
        act["cont"][k] = round(mu if greedy else max(lo, min(hi, rng.gauss(mu, st["sigma"]))), 3)
    for k, st in policy["disc"].items():
        probs = _softmax([_dot(row, x) for row in st["W"]])
        if greedy:
            idx = max(range(len(probs)), key=lambda i: probs[i])
        else:
            u, acc, idx = rng.random(), 0.0, len(probs) - 1
            for i, p in enumerate(probs):
                if u <= (acc := acc + p):
                    idx = i
                    break
        act["disc"][k] = st["choices"][idx]
    return act


def update_policy(policy: dict, x: list[float], ctx_key: str, action: dict, reward: float,
                  specs: dict = CONT_SPECS, lr_scale: float = 1.0) -> dict:
    """Baseline-subtracted REINFORCE update with neutral 0.5 prior, gradient clipping, and sigma decay."""
    lr, base = policy.get("lr", 0.25) * lr_scale, policy["baselines"].get(ctx_key, 0.5)
    adv = max(-1.0, min(1.0, reward - base))
    policy["baselines"][ctx_key] = round(0.7 * base + 0.3 * reward, 4)
    for k, (lo, hi, _, _, min_sig) in specs.items():
        st = policy["cont"][k]
        mu, sig = max(lo, min(hi, _dot(st["w"], x))), max(min_sig, st["sigma"])
        step = max(-0.35, min(0.35, lr * adv * max(-2.5, min(2.5, (action["cont"][k] - mu) / sig))))
        st["w"] = [round(w + step * xi * sig * 0.6, 5) for w, xi in zip(st["w"], x)]
        st["w"][0] = round(max(lo, min(hi, st["w"][0])), 5)
        st["sigma"] = round(max(min_sig, sig * (0.94 if lr_scale >= 1.0 else 0.97)), 5)
    for k, st in policy["disc"].items():
        probs, chosen = _softmax([_dot(row, x) for row in st["W"]]), st["choices"].index(action["disc"][k])
        for j, row in enumerate(st["W"]):
            g = (1.0 if j == chosen else 0.0) - probs[j]
            st["W"][j] = [round(max(-4.0, min(4.0, w + lr * adv * g * xi)), 5) for w, xi in zip(row, x)]
    policy["step"] += 1
    return policy


def beat_override(bact: dict, agent: str) -> dict:
    fam, model, _ = transport.resolve(agent)
    c, d = bact["cont"], bact["disc"]
    tlo = round(c["trim_lo"], 2)
    return {
        "stage_agents": {"polish": f"{fam}:{model}:{d['polish_effort']}"},
        "trim_lo": tlo, "trim_hi": round(min(0.92, tlo + 0.12), 2),
        "polish_note": " ".join(p for p in (VOICE_NOTES[d["voice_mode"]], TRIM_NOTES[d["trim_style"]]) if p),
        "diag": {k: c[k] for k in ("was_floor", "but_floor", "comma_floor", "hype_cap")},
    }


def to_tuning(action: dict, agent: str, policy: dict | None = None) -> tuple[int, dict]:
    """Translate Arc action (+ optional learned Tier-1 beat overrides) into (target_words, tuning.json)."""
    fam, model, eff = transport.resolve(agent)
    base, c, d = f"{fam}:{model}:{eff}", action["cont"], action["disc"]
    tw, tlo = int(round(c["target_words"] / 100.0) * 100), round(c["trim_lo"], 2)
    em, stage_agents = d["effort_mode"], {"pitch": base, "plan": base, "draft": base, "polish": base}
    if em == "high-plan-med-rest": stage_agents["plan"] = f"{fam}:{model}:high"
    elif em == "med-plan-high-draft": stage_agents["draft"] = f"{fam}:{model}:high"
    elif em == "codex-draft-agy-polish": stage_agents.update(draft="codex:gpt-6.2-sol:medium", polish="agy:gemini-4-neon:medium")
    elif em == "agy-plan-codex-draft": stage_agents.update(plan="agy:gemini-4-neon:medium", draft="codex:gpt-6.2-sol:medium", polish="codex:gpt-6.2-sol:medium")
    scene_note = (f"STRICT 2-scene cap for ~{tw}w total (~{tw // 2}w per scene); cut filler recaps."
                  if d["scenes"] == "2-strict" else f"Plan 2 scenes (3 only on climax) targeting ~{tw}w total.")
    v_note, c_note = VOICE_NOTES[d["voice_mode"]], COST_NOTES[d["cost_mode"]]
    tuning = {
        "stage_agents": stage_agents, "trim_lo": tlo, "trim_hi": round(min(0.92, tlo + 0.12), 2),
        "pitch_note": c_note, "plan_note": " ".join(p for p in (scene_note, c_note) if p),
        "draft_note": " ".join(p for p in (f"Hard pacing target: ~{tw} words total; wrap tightly under {int(tw * 1.25)} words.", v_note) if p),
        "polish_note": v_note, "diag": {k: c[k] for k in ("was_floor", "but_floor", "comma_floor", "hype_cap")},
    }
    if (bpol := (policy or {}).get("beat")) and bpol.get("step", 0) > 0:
        pa, pf = stage_agents["polish"], transport.resolve(stage_agents["polish"])[0]
        tuning["beats"] = {b: beat_override(sample_action(bpol, beat_context(pa, b, pf == "agy")[0], greedy=True, specs=BEAT_SPECS), pa)
                           for b in ("opening", "middle", "climax")}
    return tw, tuning


def objective_penalties(slug: str, target_words: int) -> dict:
    root = serial.folder(slug)
    n = serial.done(root)
    if n < 1:
        return {"chapters": 0, "avg_words": 0, "retry_rate": 1.0, "tells_rate": 1.0, "bloat_rate": 1.0}
    draws = [len(e.get("draws", [])) for e in serial.manifest(root).get("stages", {}).values() if e.get("draws")]
    ws, over_t, bloated = [], 0, 0
    for ch in range(1, n + 1):
        txt = serial.text(root, f"ch{ch:02d}/chapter.md")
        w = tells.words(txt)
        ws.append(w); over_t += int(bool(tells.over(txt))); bloated += int(w > target_words * 1.45)
    return {"chapters": n, "avg_words": sum(ws) // n, "sheet": len(sheet.read(serial.text(root, f"ch{n:02d}/sheet.txt"))),
            "retry_rate": round(sum(max(0, d - 1) for d in draws) / max(len(draws), 1), 3),
            "tells_rate": round(over_t / n, 3), "bloat_rate": round(bloated / n, 3)}


def composite_reward(win_rate: float, pen: dict) -> float:
    return round(win_rate - 0.15 * pen["retry_rate"] - 0.10 * pen["tells_rate"] - 0.10 * pen["bloat_rate"], 4)

def load_jsonl(path: Path) -> list[dict]:
    rows = []
    for line in files.read(path).splitlines() if path.is_file() else []:
        with contextlib.suppress(ValueError): rows.append(json.loads(line))
    return rows

def append_episode(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = path.is_file() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with open(path, "ab") as handle:
        handle.write(b"\n" * torn + json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n"); handle.flush(); os.fsync(handle.fileno())


def eval_against_anchors(troot: Path, slug: str, anchors: list[str], chapters: list[int],
                         judges: list[str], call=transport.send) -> tuple[float, list[dict]]:
    arena = importlib.import_module("arena")
    dossiers = {b: arena.dossier(b, chapters=chapters) for b in [slug, *anchors]}
    eval_dir = troot / "arena" / slug; eval_dir.mkdir(parents=True, exist_ok=True)
    rows = [arena.judge_once(eval_dir, slug, anc, order, j, dossiers, call=call)
            for anc in anchors for j in judges for order in ("ab", "ba")]
    w, d, l = arena.score_matches([slug, *anchors], rows)["wdl"][slug]
    return round((w + 0.5 * d) / max(w + d + l, 1), 4), rows


def run_polish_step(name: str, book: str, ch: int, agent: str, judges: list[str] | None = None,
                    vs: str = "chapter", call=transport.send) -> dict:
    """Tier 1 fast Chapter/Beat RL: polish an existing raw draft with sampled beat knobs and judge blinded."""
    root, sroot = tuner_root(name), serial.folder(book)
    policy = files.load(root / "policy.json") if (root / "policy.json").is_file() else init_policy()
    bpol = ensure_beat(policy)
    here, last, target = f"ch{ch:02d}", f"ch{ch - 1:02d}", files.load(sroot / "serial.json")["words"]
    bible, before_text = serial.text(sroot, "ch00/bible.md"), serial.text(sroot, f"{last}/sheet.txt")
    draft_body = serial.text(sroot, f"{here}/draft.md") or serial.text(sroot, f"{here}/chapter.md")
    base_body = serial.text(sroot, f"{here}/{'draft.md' if vs == 'draft' else 'chapter.md'}")
    plan, state_txt = serial.text(sroot, f"{here}/plan.md"), serial.text(sroot, f"{here}/state.md")
    dw, beat = tells.words(draft_body), ("opening" if ch == 1 else ("climax" if ch % 6 == 0 else "middle"))
    bx, bkey = beat_context(agent, beat, dw > round(1.30 * target))
    bact = sample_action(bpol, bx, rng=random.Random(policy.get("seed", 42) + 31337 + bpol["step"] * 7919), specs=BEAT_SPECS)
    ov, judges = beat_override(bact, agent), judges or DEF_JUDGES
    p_agent = ov["stage_agents"]["polish"]
    for a in set([p_agent, *judges]):
        serial.pinned(a)
    ds, notes = tells.shape(draft_body), tells.diagnose(draft_body, cfg={**ov["diag"], "trim": dw > round(1.30 * target)})
    if ov["polish_note"]:
        notes.append(ov["polish_note"])
    trim_cap = max(round(1.35 * target), round(dw * 1.03)) if dw > round(1.30 * target) else 0
    if trim_cap:
        lo, hi = max(target, round(dw * ov["trim_lo"])), max(round(1.15 * target), round(dw * ov["trim_hi"]))
        notes.insert(0, f"Draft is long ({dw}w vs {target}w target): trim down toward ~{lo}-{hi}w (never exceed {trim_cap}w; do NOT expand).")
    diag = "\n".join([f"- Draft ({dw}w vs {target}w): comma {ds['comma_1k']:.0f}/1k, was {ds['was_1k']:.1f}/1k, but {ds['but_1k']:.1f}/1k, hype {ds['hype_1k']:.1f}/1k."] + [f"- {ln}" for ln in notes])
    parts = [("voice", "ch00/bible.md#voice", checks.voice_reference(bible)), ("sheet", f"{last}/sheet.txt", before_text),
             ("state", f"{here}/state.md", state_txt), ("plan", f"{here}/plan.md", plan), ("diagnostics", "beat-rl", diag), ("draft", f"{here}/draft.md", draft_body)]
    ep_id, pdir = bpol["step"] + 1, root / "beats" / f"b{bpol['step'] + 1:02d}-{book}-{here}"
    prompt = prompts.POLISH.format(n=ch, words=target) + "".join(f"\n{prompts.PARTS[lbl]}:\n{b.strip()}\n" for lbl, _, b in parts)
    raw, _ = serial.ask(pdir, "polish", prompt, call, p_agent)
    cand = checks.normalize(raw)[0]
    ranks = sheet.ladder(checks.section(bible, ("System & Mechanics", "System")) or "")
    fails = checks.hard("chapter", cand, raw=raw, target=target, n=ch, before=sheet.read(before_text), ranks=ranks, rise_plan=checks.planned(plan))
    cw = tells.words(cand)
    if trim_cap and cw > trim_cap:
        fails.append(f"length: {cw}w exceeds trim cap {trim_cap}w")
    print(f"[tuner:{name}:beat] ep {ep_id} {book}/{here} ({beat}) {p_agent} {dw}w->{cw}w disc={bact['disc']}", flush=True)
    if fails:
        win_rate, reward = 0.0, -0.25
    else:
        arena = importlib.import_module("arena")
        dossiers = {"cand": f"## Chapter {ch}\n{arena._trim_paragraphs(cand, 14000)}", "base": f"## Chapter {ch}\n{arena._trim_paragraphs(base_body, 14000)}"}
        matches = [arena.judge_once(pdir / "judge", "cand", "base", order, j, dossiers, call=call) for j in judges for order in ("ab", "ba")]
        w, d, l = arena.score_matches(["cand", "base"], matches)["wdl"]["cand"]
        win_rate = round((w + 0.5 * d) / max(w + d + l, 1), 4)
        bloat_pen = min(0.25, max(0.0, (cw / max(target, 1) - 1.35) * 0.20))
        reward = round(win_rate - 0.15 * int(bool(tells.over(cand))) - bloat_pen, 4)
    update_policy(bpol, bx, bkey, bact, reward, specs=BEAT_SPECS)
    files.save(root / "policy.json", policy)
    row = {"ep": ep_id, "book": book, "ch": ch, "beat": beat, "agent": agent, "ctx": bkey, "bloated": dw > round(1.30 * target),
           "draft_w": dw, "cand_w": cw, "base_w": tells.words(base_body), "action": bact, "fails": fails[:3], "win_rate": win_rate, "reward": reward}
    append_episode(root / "beat_episodes.jsonl", row)
    write_summary(name)
    return row


def run_step(name: str, brief_path: Path, agent: str, anchors: list[str], chapters: int = 3,
             judges: list[str] | None = None, call=transport.send) -> dict:
    """Tier 2 Arc-level RL: generate 3-6ch serial (inheriting Tier-1 beat overrides) and evaluate vs anchors."""
    root = tuner_root(name)
    policy = files.load(root / "policy.json") if (root / "policy.json").is_file() else init_policy()
    x, ctx_key = context(agent, files.read(brief_path))
    action = sample_action(policy, x, rng=random.Random(policy.get("seed", 42) + policy["step"] * 7919))
    tw, tuning = to_tuning(action, agent, policy=policy)
    ep_id, slug = policy["step"] + 1, f"tune-{name}-e{policy['step'] + 1:02d}"
    sroot = serial.folder(slug); sroot.mkdir(parents=True, exist_ok=True); files.save(sroot / "tuning.json", tuning)
    judges = judges or DEF_JUDGES
    for a in set([agent, *tuning["stage_agents"].values(), *judges]):
        serial.pinned(a)
    print(f"[tuner:{name}] ep {ep_id} slug={slug} agent={agent} tw={tw} disc={action['disc']}", flush=True)
    try:
        serial.new(slug, brief_path, tw, agent, call=call)
        if (rem := chapters - serial.done(sroot)) > 0:
            for rep in serial.next_chapters(slug, rem, agent, call=call, polish=True):
                print(f"[tuner:{name}] ep {ep_id} ready: {rep.parent.name}", flush=True)
        ch_sample = sorted({1, chapters}) if chapters <= 3 else sorted({1, (chapters + 1) // 2, chapters})
        win_rate, matches = eval_against_anchors(root, slug, anchors, ch_sample, judges, call=call)
        pen = objective_penalties(slug, tw)
        reward = composite_reward(win_rate, pen)
    except serial.Stop as err:
        print(f"[tuner:{name}] ep {ep_id} stopped ({err}); penalizing policy", flush=True)
        win_rate, matches, pen, reward = 0.0, [], objective_penalties(slug, tw), -0.25
    update_policy(policy, x, ctx_key, action, reward)
    files.save(root / "policy.json", policy)
    row = {"ep": ep_id, "slug": slug, "agent": agent, "ctx": ctx_key, "brief": brief_path.name, "anchors": anchors,
           "action": action, "target_words": tw, "win_rate": win_rate, "penalties": pen, "reward": reward,
           "matches": [{"a": m["a"], "b": m["b"], "order": m["order"], "judge": m["judge"], "winner": m["winner"]} for m in matches]}
    append_episode(root / "episodes.jsonl", row)
    write_summary(name)
    return row


def promote_cup(name: str, cup_name: str) -> list[dict]:
    """Tier 3 Book/Championship RL: feed long-horizon Arena cup win rates back into Arc policy (0.5x weight)."""
    arena, root = importlib.import_module("arena"), tuner_root(name)
    policy = files.load(root / "policy.json")
    matches = arena.load_matches(arena.arena_root(cup_name) / "matches.jsonl")
    scored = arena.score_matches(sorted({b for m in matches for b in (m["a"], m["b"])}), matches)
    seen, added = {(p["cup"], p["slug"]) for p in load_jsonl(root / "promotions.jsonl")}, []
    for ep in load_jsonl(root / "episodes.jsonl"):
        slug = ep["slug"]
        if slug not in scored["wdl"] or (cup_name, slug) in seen:
            continue
        w, d, l = scored["wdl"][slug]
        cup_win = round((w + 0.5 * d) / max(w + d + l, 1), 4)
        promo_r = composite_reward(cup_win, ep["penalties"])
        update_policy(policy, *context(ep["agent"]), ep["action"], promo_r, lr_scale=0.5)
        rec = {"cup": cup_name, "slug": slug, "agent": ep["agent"], "elo": round(scored["overall"][slug]), "wdl": [w, d, l], "cup_win": cup_win, "promo_reward": promo_r}
        append_episode(root / "promotions.jsonl", rec)
        added.append(rec)
    if added:
        files.save(root / "policy.json", policy); write_summary(name)
    return added


def write_summary(name: str) -> Path:
    root = tuner_root(name)
    policy = files.load(root / "policy.json")
    bpol, eps, beps, promos = ensure_beat(policy), load_jsonl(root / "episodes.jsonl"), load_jsonl(root / "beat_episodes.jsonl"), load_jsonl(root / "promotions.jsonl")
    lines = [f"# LitHarness Hierarchical RL Tuner: {name} (arc={policy['step']}, beat={bpol['step']}, promo={len(promos)})", "",
             f"Arc baselines: {policy['baselines']} | Beat baselines: {bpol['baselines']}", "", "## Tier 2 — Arc Episodes", "",
             "| Ep | Slug | Agent | Brief | TargetW | AvgW | Scenes | Voice | Effort | Arena Win% | Reward |",
             "|---:|---|---|---|---:|---:|---|---|---|---:|---:|"]
    for e in eps:
        d = e["action"]["disc"]
        lines.append(f"| {e['ep']} | {e['slug']} | {e['ctx']} | {e['brief']} | {e['target_words']} | {e['penalties']['avg_words']} | "
                     f"{d['scenes']} | {d['voice_mode']} | {d['effort_mode']} | {100 * e['win_rate']:.0f}% | **{e['reward']:.3f}** |")
    if beps:
        lines += ["", "## Tier 1 — Chapter/Beat Polish Episodes", "",
                  "| Ep | Book/Ch | Beat | Agent | Words (Draft->Pol) | Effort | Style | Voice | Win% | Reward |",
                  "|---:|---|---|---|---|---|---|---|---:|---:|"]
        for b in beps:
            d = b["action"]["disc"]
            lines.append(f"| {b['ep']} | {b['book']}/ch{b['ch']:02d} | {b['beat']} | {b['ctx']} | {b['draft_w']}->{b['cand_w']} | "
                         f"{d['polish_effort']} | {d['trim_style']} | {d['voice_mode']} | {100 * b['win_rate']:.0f}% | **{b['reward']:.3f}** |")
    if promos:
        lines += ["", "## Tier 3 — Book/Championship Promotions", ""] + [
            f"- `{p['cup']}` / `{p['slug']}`: Elo **{p['elo']}** (W-D-L {p['wdl']}, win {100 * p['cup_win']:.0f}%, reward **{p['promo_reward']:.3f}**)" for p in promos]
    lines += ["", "## Greedy Learned Policy Per Backend", ""]
    for ag in DEF_JUDGES:
        x, key = context(ag)
        best = sample_action(policy, x, greedy=True)
        lines.append(f"- **{key} Arc**: cont={best['cont']} | disc={best['disc']}")
        if bpol["step"] > 0:
            lines += [f"  - *{bt}*: trim_lo={bb['cont']['trim_lo']} | disc={bb['disc']}" for bt in ("opening", "middle", "climax")
                      for bb in [sample_action(bpol, beat_context(ag, bt, key == "agy")[0], greedy=True, specs=BEAT_SPECS)]]
    out = root / "summary.md"
    files.write(out, "\n".join(lines) + "\n")
    return out


def replay_policy(name: str) -> dict:
    """Recompute Arc + Beat + Promotion policy.json cleanly from stored jsonl logs."""
    root = tuner_root(name)
    old = files.load(root / "policy.json")
    policy = init_policy(allow_hybrid=old.get("allow_hybrid", False), lr=old.get("lr", 0.25), seed=old.get("seed", 42))
    eps = {e["slug"]: e for e in load_jsonl(root / "episodes.jsonl")}
    for ep in eps.values():
        update_policy(policy, *context(ep["agent"]), ep["action"], ep["reward"])
    for p in load_jsonl(root / "promotions.jsonl"):
        if ep := eps.get(p["slug"]):
            update_policy(policy, *context(ep["agent"]), ep["action"], p["promo_reward"], lr_scale=0.5)
    for b in load_jsonl(root / "beat_episodes.jsonl"):
        update_policy(policy["beat"], *beat_context(b["agent"], b["beat"], b.get("bloated", False)), b["action"], b["reward"], specs=BEAT_SPECS)
    files.save(root / "policy.json", policy); write_summary(name)
    return policy


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hierarchical 3-tier RL parameter controller for LitHarness.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--name", required=True); p.add_argument("--allow-hybrid", action="store_true"); p.add_argument("--seed", type=int, default=42)
    p = sub.add_parser("polish-step"); p.add_argument("--name", required=True); p.add_argument("--book", required=True); p.add_argument("--chapter", type=int, required=True)
    p.add_argument("--agent", default="agy:gemini-4-neon:medium"); p.add_argument("--vs", choices=("chapter", "draft"), default="chapter"); p.add_argument("--judges", default=",".join(DEF_JUDGES))
    p = sub.add_parser("step"); p.add_argument("--name", required=True); p.add_argument("--brief", required=True); p.add_argument("--agent", default="agy:gemini-4-neon:medium")
    p.add_argument("--anchors", required=True); p.add_argument("--chapters", type=int, default=3); p.add_argument("--judges", default=",".join(DEF_JUDGES))
    p = sub.add_parser("promote"); p.add_argument("--name", required=True); p.add_argument("--cup", required=True)
    p = sub.add_parser("best"); p.add_argument("--name", required=True); p.add_argument("--agent", required=True); p.add_argument("--brief", default=""); p.add_argument("--out", default="")
    sub.add_parser("replay").add_argument("--name", required=True); sub.add_parser("report").add_argument("--name", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "init":
        p = tuner_root(args.name) / "policy.json"; files.save(p, init_policy(allow_hybrid=args.allow_hybrid, seed=args.seed)); print(f"initialized: {p}")
    elif args.cmd == "polish-step":
        print(json.dumps(run_polish_step(args.name, args.book, args.chapter, args.agent, [j.strip() for j in args.judges.split(",") if j.strip()], vs=args.vs), indent=2))
    elif args.cmd == "step":
        print(json.dumps(run_step(args.name, Path(args.brief), args.agent, [s.strip() for s in args.anchors.split(",") if s.strip()], chapters=args.chapters, judges=[j.strip() for j in args.judges.split(",") if j.strip()]), indent=2))
    elif args.cmd == "promote": print(json.dumps(promote_cup(args.name, args.cup), indent=2))
    elif args.cmd == "best":
        policy = files.load(tuner_root(args.name) / "policy.json")
        tw, tuning = to_tuning(sample_action(policy, context(args.agent, files.read(Path(args.brief)) if args.brief else "")[0], greedy=True), args.agent, policy=policy)
        if args.out: files.save(Path(args.out), tuning)
        print(json.dumps({"target_words": tw, "tuning": tuning}, indent=2))
    else:
        if args.cmd == "replay": replay_policy(args.name)
        print(files.read(write_summary(args.name)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
