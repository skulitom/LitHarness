"""Small contextual RL controller (Linear-Gaussian + Softmax REINFORCE) that tunes LitHarness writer parameters.

    python tuner.py init --name NAME [--allow-hybrid] [--seed 42]
    python tuner.py step --name NAME --brief FILE --agent AGENT --anchors A,B [--chapters 3] [--judges J1,J2]
    python tuner.py best --name NAME --agent AGENT [--brief FILE] [--out PATH]
    python tuner.py report --name NAME

Learns separate parameter profiles per writer backend (agy vs codex) using blinded, order-swapped
Arena win rates against frozen anchor books minus hard penalties for retries, tell violations, and
chapter bloat. Policy state and episodes live under $LITHARNESS_HOME/evals/tuner/, outside git.
"""
from __future__ import annotations

import argparse, contextlib, importlib, json, math, os, random, re
from pathlib import Path

from litharness import files, serial, sheet, tells, transport

CTX_DIM = 4  # [bias, is_agy, is_codex, is_long_brief]
CONT_SPECS = {
    "target_words": (1600.0, 2800.0, 2200.0, 260.0, 80.0),   # (lo, hi, init_mu, init_sigma, min_sigma)
    "trim_lo":      (0.55,   0.82,   0.66,   0.07,  0.025),
    "was_floor":    (14.0,   21.0,   17.0,   1.8,   0.6),
    "but_floor":    (3.5,    5.5,    4.2,    0.55,  0.2),
    "comma_floor":  (42.0,   54.0,   46.5,   3.0,   1.0),
    "hype_cap":     (3.0,    6.5,    4.5,    0.9,   0.3),
}
DISC_BASE = {
    "scenes": ("2-strict", "2-flex"),
    "voice_mode": ("restrained-subtext", "balanced", "high-heat"),
    "cost_mode": ("high-friction", "balanced"),
    "effort_mode": ("medium-all", "high-plan-med-rest", "med-plan-high-draft"),
}
HYBRID_EFFORTS = ("medium-all", "high-plan-med-rest", "med-plan-high-draft", "codex-draft-agy-polish", "agy-plan-codex-draft")
VOICE_NOTES = {
    "restrained-subtext": "Favor sharp subtext, spare dialogue, and understated physical detail over loud quips or recap.",
    "balanced": "",
    "high-heat": "Lean into vivid sensory heat, sharp emotional urgency, and punchy character banter.",
}
COST_NOTES = {
    "high-friction": "Keep resources tight (starting stats 5-12, pools 20-70); every victory must carry visible physical or strategic cost.",
    "balanced": "",
}


def tuner_root(name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        raise ValueError("Tuner name must be lowercase letters, digits, and hyphens")
    return files.home() / "evals" / "tuner" / name


def context(agent: str, brief_text: str = "") -> tuple[list[float], str]:
    fam = transport.resolve(agent)[0]
    long_b = 1.0 if tells.words(brief_text) >= 60 else 0.0
    return [1.0, 1.0 if fam == "agy" else 0.0, 1.0 if fam == "codex" else 0.0, long_b], fam


def init_policy(allow_hybrid: bool = False, lr: float = 0.25, seed: int = 42) -> dict:
    disc = {**DISC_BASE, "effort_mode": HYBRID_EFFORTS if allow_hybrid else DISC_BASE["effort_mode"]}
    return {
        "version": 1, "allow_hybrid": allow_hybrid, "lr": lr, "seed": seed, "step": 0,
        "baselines": {}, "cont": {k: {"w": [mu, 0.0, 0.0, 0.0], "sigma": sig}
                                  for k, (_, _, mu, sig, _) in CONT_SPECS.items()},
        "disc": {k: {"choices": list(opts), "W": [[0.0] * CTX_DIM for _ in opts]} for k, opts in disc.items()},
    }


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _softmax(logits: list[float]) -> list[float]:
    m = max(logits)
    ex = [math.exp(max(-20.0, min(20.0, z - m))) for z in logits]
    s = sum(ex)
    return [v / s for v in ex]


def sample_action(policy: dict, x: list[float], rng: random.Random | None = None, greedy: bool = False) -> dict:
    rng = rng or random.Random()
    act = {"cont": {}, "disc": {}}
    for k, (lo, hi, _, _, _) in CONT_SPECS.items():
        st = policy["cont"][k]
        mu = max(lo, min(hi, _dot(st["w"], x)))
        val = mu if greedy else max(lo, min(hi, rng.gauss(mu, st["sigma"])))
        act["cont"][k] = round(val, 3)
    for k, st in policy["disc"].items():
        probs = _softmax([_dot(row, x) for row in st["W"]])
        if greedy:
            idx = max(range(len(probs)), key=lambda i: probs[i])
        else:
            u, acc, idx = rng.random(), 0.0, len(probs) - 1
            for i, p in enumerate(probs):
                acc += p
                if u <= acc:
                    idx = i
                    break
        act["disc"][k] = st["choices"][idx]
    return act


def update_policy(policy: dict, x: list[float], ctx_key: str, action: dict, reward: float) -> dict:
    """Baseline-subtracted REINFORCE update with neutral 0.5 prior, gradient clipping, and sigma decay."""
    lr = policy.get("lr", 0.25)
    base = policy["baselines"].get(ctx_key, 0.5)
    adv = max(-1.0, min(1.0, reward - base))
    policy["baselines"][ctx_key] = round(0.7 * base + 0.3 * reward, 4)
    for k, (lo, hi, _, _, min_sig) in CONT_SPECS.items():
        st = policy["cont"][k]
        mu = max(lo, min(hi, _dot(st["w"], x)))
        sig = max(min_sig, st["sigma"])
        span = hi - lo
        step = max(-0.25, min(0.25, lr * adv * ((action["cont"][k] - mu) / (sig * sig)) * (sig * 0.25)))
        st["w"] = [round(w + step * xi * span * 0.15, 5) for w, xi in zip(st["w"], x)]
        st["w"][0] = round(max(lo, min(hi, st["w"][0])), 5)
        st["sigma"] = round(max(min_sig, sig * 0.94), 5)
    for k, st in policy["disc"].items():
        probs = _softmax([_dot(row, x) for row in st["W"]])
        chosen = st["choices"].index(action["disc"][k])
        for j, row in enumerate(st["W"]):
            g = (1.0 if j == chosen else 0.0) - probs[j]
            st["W"][j] = [round(max(-4.0, min(4.0, w + lr * adv * g * xi)), 5) for w, xi in zip(row, x)]
    policy["step"] += 1
    return policy


def to_tuning(action: dict, agent: str) -> tuple[int, dict]:
    """Translate sampled RL action into (target_words, tuning.json dict) for serial.py."""
    fam, model, eff = transport.resolve(agent)
    base = f"{fam}:{model}:{eff}"
    c, d = action["cont"], action["disc"]
    tw = int(round(c["target_words"] / 100.0) * 100)
    trim_lo = round(c["trim_lo"], 2)
    trim_hi = round(min(0.92, trim_lo + 0.12), 2)
    em = d["effort_mode"]
    stage_agents = {"pitch": base, "plan": base, "draft": base, "polish": base}
    if em == "high-plan-med-rest":
        stage_agents["plan"] = f"{fam}:{model}:high"
    elif em == "med-plan-high-draft":
        stage_agents["draft"] = f"{fam}:{model}:high"
    elif em == "codex-draft-agy-polish":
        stage_agents.update(draft="codex:gpt-6.2-sol:medium", polish="agy:gemini-4-neon:medium")
    elif em == "agy-plan-codex-draft":
        stage_agents.update(plan="agy:gemini-4-neon:medium", draft="codex:gpt-6.2-sol:medium", polish="codex:gpt-6.2-sol:medium")
    scene_note = (f"STRICT 2-scene cap for ~{tw}w total (~{tw // 2}w per scene); cut filler recaps."
                  if d["scenes"] == "2-strict" else f"Plan 2 scenes (3 only on climax) targeting ~{tw}w total.")
    v_note, c_note = VOICE_NOTES[d["voice_mode"]], COST_NOTES[d["cost_mode"]]
    tuning = {
        "stage_agents": stage_agents, "trim_lo": trim_lo, "trim_hi": trim_hi,
        "pitch_note": c_note,
        "plan_note": " ".join(p for p in (scene_note, c_note) if p),
        "draft_note": " ".join(p for p in (f"Hard pacing target: ~{tw} words total; wrap tightly under {int(tw * 1.25)} words.", v_note) if p),
        "polish_note": v_note,
        "diag": {"was_floor": c["was_floor"], "but_floor": c["but_floor"], "comma_floor": c["comma_floor"], "hype_cap": c["hype_cap"]},
    }
    return tw, tuning


def objective_penalties(slug: str, target_words: int) -> dict:
    root = serial.folder(slug)
    n = serial.done(root)
    if n < 1:
        return {"chapters": 0, "avg_words": 0, "retry_rate": 1.0, "tells_rate": 1.0, "bloat_rate": 1.0}
    m = serial.manifest(root)
    draws = [len(e.get("draws", [])) for k, e in m.get("stages", {}).items() if e.get("draws")]
    retries = sum(max(0, d - 1) for d in draws)
    ws, over_t, bloated = [], 0, 0
    for ch in range(1, n + 1):
        txt = serial.text(root, f"ch{ch:02d}/chapter.md")
        w = tells.words(txt)
        ws.append(w)
        over_t += int(bool(tells.over(txt)))
        bloated += int(w > target_words * 1.45)
    return {
        "chapters": n, "avg_words": sum(ws) // n, "sheet": len(sheet.read(serial.text(root, f"ch{n:02d}/sheet.txt"))),
        "retry_rate": round(retries / max(len(draws), 1), 3),
        "tells_rate": round(over_t / n, 3), "bloat_rate": round(bloated / n, 3),
    }


def composite_reward(win_rate: float, pen: dict) -> float:
    return round(win_rate - 0.15 * pen["retry_rate"] - 0.10 * pen["tells_rate"] - 0.10 * pen["bloat_rate"], 4)


def load_episodes(path: Path) -> list[dict]:
    rows = []
    for line in files.read(path).splitlines() if path.is_file() else []:
        with contextlib.suppress(ValueError):
            rows.append(json.loads(line))
    return rows


def append_episode(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torn = path.is_file() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with open(path, "ab") as handle:
        handle.write(b"\n" * torn + json.dumps(row, ensure_ascii=False).encode("utf-8") + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def eval_against_anchors(troot: Path, slug: str, anchors: list[str], chapters: list[int],
                         judges: list[str], call=transport.send) -> tuple[float, list[dict]]:
    arena = importlib.import_module("arena")
    dossiers = {b: arena.dossier(b, chapters=chapters) for b in [slug, *anchors]}
    eval_dir = troot / "arena" / slug
    eval_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for anc in anchors:
        for j in judges:
            for order in ("ab", "ba"):
                rows.append(arena.judge_once(eval_dir, slug, anc, order, j, dossiers, call=call))
    scored = arena.score_matches([slug, *anchors], rows)
    w, d, l = scored["wdl"][slug]
    win_rate = (w + 0.5 * d) / max(w + d + l, 1)
    return round(win_rate, 4), rows


def run_step(name: str, brief_path: Path, agent: str, anchors: list[str], chapters: int = 3,
             judges: list[str] | None = None, call=transport.send) -> dict:
    root = tuner_root(name)
    policy = files.load(root / "policy.json") if (root / "policy.json").is_file() else init_policy()
    brief = files.read(brief_path)
    x, ctx_key = context(agent, brief)
    rng = random.Random(policy.get("seed", 42) + policy["step"] * 7919)
    action = sample_action(policy, x, rng=rng, greedy=False)
    tw, tuning = to_tuning(action, agent)
    ep_id = policy["step"] + 1
    slug = f"tune-{name}-e{ep_id:02d}"
    sroot = serial.folder(slug)
    sroot.mkdir(parents=True, exist_ok=True)
    files.save(sroot / "tuning.json", tuning)
    judges = judges or ["agy:gemini-4-neon:medium", "codex:gpt-6.2-sol:medium"]
    for a in set([agent, *tuning["stage_agents"].values(), *judges]):
        serial.pinned(a)
    print(f"[tuner:{name}] ep {ep_id} slug={slug} agent={agent} tw={tw} disc={action['disc']}", flush=True)
    try:
        serial.new(slug, brief_path, tw, agent, call=call)
        rem = chapters - serial.done(sroot)
        if rem > 0:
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


def write_summary(name: str) -> Path:
    root = tuner_root(name)
    policy = files.load(root / "policy.json")
    eps = load_episodes(root / "episodes.jsonl")
    lines = [
        f"# LitHarness RL Writer Tuner: {name} (step {policy['step']})", "",
        f"Baselines: {policy['baselines']} | Allow hybrid: {policy.get('allow_hybrid', False)}", "",
        "## Episodes", "",
        "| Ep | Slug | Agent | Brief | TargetW | AvgW | Scenes | Voice | Effort | Arena Win% | Reward |",
        "|---:|---|---|---|---:|---:|---|---|---|---:|---:|",
    ]
    for e in eps:
        d = e["action"]["disc"]
        lines.append(f"| {e['ep']} | {e['slug']} | {e['ctx']} | {e['brief']} | {e['target_words']} | "
                     f"{e['penalties']['avg_words']} | {d['scenes']} | {d['voice_mode']} | {d['effort_mode']} | "
                     f"{100 * e['win_rate']:.0f}% | **{e['reward']:.3f}** |")
    lines += ["", "## Greedy Learned Policy Per Backend", ""]
    for ag in ("agy:gemini-4-neon:medium", "codex:gpt-6.2-sol:medium"):
        x, key = context(ag)
        best = sample_action(policy, x, greedy=True)
        lines.append(f"- **{key}** (`{ag}`): cont={best['cont']} | disc={best['disc']}")
    out = root / "summary.md"
    files.write(out, "\n".join(lines) + "\n")
    return out


def replay_policy(name: str) -> dict:
    """Recompute policy.json cleanly from stored episodes.jsonl using current update rules."""
    root = tuner_root(name)
    old = files.load(root / "policy.json")
    policy = init_policy(allow_hybrid=old.get("allow_hybrid", False), lr=old.get("lr", 0.25), seed=old.get("seed", 42))
    for ep in load_episodes(root / "episodes.jsonl"):
        x, ctx_key = context(ep["agent"])
        update_policy(policy, x, ctx_key, ep["action"], ep["reward"])
    files.save(root / "policy.json", policy)
    write_summary(name)
    return policy


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Contextual RL parameter controller for LitHarness writers.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init")
    p_init.add_argument("--name", required=True); p_init.add_argument("--allow-hybrid", action="store_true")
    p_init.add_argument("--seed", type=int, default=42)
    p_step = sub.add_parser("step")
    p_step.add_argument("--name", required=True); p_step.add_argument("--brief", required=True)
    p_step.add_argument("--agent", default="agy:gemini-4-neon:medium")
    p_step.add_argument("--anchors", required=True, help="Comma-separated frozen anchor serial slugs")
    p_step.add_argument("--chapters", type=int, default=3)
    p_step.add_argument("--judges", default="agy:gemini-4-neon:medium,codex:gpt-6.2-sol:medium")
    p_best = sub.add_parser("best")
    p_best.add_argument("--name", required=True); p_best.add_argument("--agent", required=True)
    p_best.add_argument("--brief", default=""); p_best.add_argument("--out", default="")
    sub.add_parser("replay").add_argument("--name", required=True)
    sub.add_parser("report").add_argument("--name", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "init":
        root = tuner_root(args.name)
        files.save(root / "policy.json", init_policy(allow_hybrid=args.allow_hybrid, seed=args.seed))
        print(f"initialized: {root / 'policy.json'}")
        return 0
    if args.cmd == "step":
        row = run_step(args.name, Path(args.brief), args.agent, [s.strip() for s in args.anchors.split(",") if s.strip()],
                       chapters=args.chapters, judges=[j.strip() for j in args.judges.split(",") if j.strip()])
        print(json.dumps(row, indent=2))
        return 0
    if args.cmd == "best":
        policy = files.load(tuner_root(args.name) / "policy.json")
        x, _ = context(args.agent, files.read(Path(args.brief)) if args.brief else "")
        tw, tuning = to_tuning(sample_action(policy, x, greedy=True), args.agent)
        payload = {"target_words": tw, "tuning": tuning}
        if args.out:
            files.save(Path(args.out), tuning)
        print(json.dumps(payload, indent=2))
        return 0
    if args.cmd == "replay":
        replay_policy(args.name)
    print(files.read(write_summary(args.name)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
