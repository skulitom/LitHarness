"""Stages over plain files under $LITHARNESS_HOME. Resuming means re-running the same command."""
from __future__ import annotations

from pathlib import Path
import re

from . import checks, files, prompts, recall, sheet, tells, transport

DRAWS, RETRIES, MAX_REQUEST, MAX_CHAPTERS, BRIEF_WORDS, OVER_TOKENS = 3, 2, 80_000, 10, 300, 80_000


class Stop(Exception):
    """Needs a person (exit 1): drawn out, or refused before spending."""


def folder(slug: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", slug):
        raise ValueError("A slug is lowercase letters, digits and hyphens")
    return files.home() / "serials" / slug


def text(root: Path, name: str) -> str:
    return files.read(root / name) if (root / name).is_file() else ""


def manifest(root: Path) -> dict:
    found = files.load(root / "manifest.json") if (root / "manifest.json").is_file() else {}
    return {"stages": {}, "files": {}, **found}


def keep(root: Path, name: str, body: str) -> None:
    """Write a stage's file and record its hash, so status can flag a later hand edit."""
    record = manifest(root)
    record["files"][name] = files.write(root / name, body)
    files.save(root / "manifest.json", record)


def done(root: Path) -> int:
    return next(n for n in range(1000) if not (root / f"ch{n + 1:02d}" / "report.md").is_file())


def writer(switch: str | None = None) -> str:
    """The one agent that writes for the whole project, as agent:model:effort, kept in $LITHARNESS_HOME/agent."""
    record = files.home() / "agent"
    if switch and transport.resolve(switch)[0] == "api":
        raise ValueError("The api agent is never the project's: --DANGER-API-USE names it for one command")
    if switch:
        files.write(record, ":".join(transport.resolve(switch)) + "\n")
    return ":".join(transport.resolve(files.read(record).strip() if record.is_file() else "codex"))


def pinned(agent: str) -> None:
    """Refuses, before anything is spent, an agent that is not signed in or whose installed CLI version
    has not passed the canary; the api agent has no CLI and needs only --DANGER-API-USE and its key."""
    name, record = transport.resolve(agent)[0], files.home() / "canary.json"
    version = transport.preflight(name)
    if name != "api" and (files.load(record) if record.is_file() else {}).get(name, {}).get("version") != version:
        raise Stop(f"{version} has not passed the canary; run: python -m litharness canary {name}")


def totals(rows: list[dict]) -> dict:
    usage = {name: sum(r["usage"].get(name, 0) for r in rows if r.get("usage") is not None)
             for name in ("input_tokens", "cached_input_tokens", "output_tokens")}
    return {"calls": len(rows), "seconds": round(sum(r.get("seconds", 0) for r in rows), 3),
            "unknown_usage_calls": sum(r.get("usage") is None for r in rows), **usage,
            "uncached_input_tokens": max(0, usage["input_tokens"] - usage["cached_input_tokens"])}


def usage(root: Path, n: int) -> str:
    total = totals([files.load(p) for p in sorted((root / f"ch{n:02d}").glob("calls/*/receipt.json"))])
    tokens = total["input_tokens"] + total["output_tokens"]
    draws = ", ".join(f"{name[5:]} {entry['draws'][-1]['k']} of {entry['draws'][-1]['of']}"
                      for name, entry in manifest(root)["stages"].items()
                      if name.startswith(f"ch{n:02d}/") and entry["draws"])
    return (f"draws {draws}; {total['calls']} calls; {tokens} tokens (cached {total['cached_input_tokens']},"
            f" uncached {total['uncached_input_tokens']}, {total['unknown_usage_calls']} calls unknown);"
            f" {total['seconds']:.0f} s" + (f"; OVER {OVER_TOKENS}" if tokens > OVER_TOKENS else ""))


def ask(calls: Path, name: str, prompt: str, call, agent: str) -> tuple[str, str]:
    """(answer, call folder). A completed receipt for this exact prompt and agent is adopted without
    spending; a transport fault is retried at most RETRIES times and never counts as a draw."""
    attempts, suffix, fault = 0, 0, None
    while attempts <= RETRIES:
        directory, suffix = calls / (name if suffix == 0 else f"{name}r{suffix}"), suffix + 1
        if directory.exists():
            receipt = files.load(directory / "receipt.json") if (directory / "receipt.json").is_file() else {}
            final, asked = directory / "final.md", (receipt.get("agent", "codex"), receipt.get("model"), receipt.get("effort"))
            if (receipt.get("status") == "completed" and final.is_file() and receipt.get("output_sha256")
                    == files.digest(final) and receipt.get("prompt_sha256") == files.sha(prompt.encode())
                    and asked == transport.resolve(agent)):
                return files.read(final), directory.name
            continue
        attempts += 1
        try:
            answer, _ = call(prompt, directory, system=prompts.SYSTEM, agent=agent)
            return answer, directory.name
        except transport.Fault as error:
            fault = error
    raise transport.Fault(f"{name}: the call and {RETRIES} retries failed: {fault}")


def checked(check, output: str) -> list[str]:
    try:
        return check(output)
    except Exception as error:
        return [f"check: {type(error).__name__}: {error}"]


def stage(root: Path, n: int, name: str, template: str, parts: list[tuple[str, str, str]], check,
          call, agent: str) -> str:
    """Draw until the output passes its hard checks: at most DRAWS per input set, numbered on."""
    rendered = template.format(n=n, end=n + 5, mid=n + 2, mid2=n + 3, words=files.load(root / "serial.json")["words"])
    prompt = rendered + "".join(f"\n{prompts.PARTS[label]}:\n{body.strip()}\n" for label, _, body in parts)
    if len(prompt) > MAX_REQUEST:
        raise ValueError(f"ch{n:02d} {name}: the request is {len(prompt)} characters, over {MAX_REQUEST}")
    sent = {f"prompts.{name}": files.sha(rendered.encode()), "prompts.SYSTEM": files.sha(prompts.SYSTEM.encode()),
            **{source: files.sha(body.encode()) for _, source, body in parts}}
    key, record = files.sha(repr(sorted(sent.items())).encode()), manifest(root)
    entry = record["stages"].setdefault(f"ch{n:02d}/{name}", {"draws": []})
    same = [d for d in entry["draws"] if (d["inputs"], d.get("agent", "codex:gpt-6-astra:medium")) == (key, agent)]
    calls, window = root / f"ch{n:02d}" / "calls", len(entry["draws"]) - len(same) + DRAWS
    stored = [d for d in same if (calls / d["dir"] / "final.md").is_file()]
    for draw in [d for d in stored[::-1] if not d["fails"]] + [d for d in stored if d["fails"]]:
        if not draw["fails"] or not checked(check, files.read(calls / draw["dir"] / "final.md")):
            if draw["fails"]:
                draw.update(fails=[], located=None, rechecked=files.utc())
                files.save(root / "manifest.json", record)
            return files.read(calls / draw["dir"] / "final.md")
    while len(same) < DRAWS:
        k = len(entry["draws"]) + 1
        print(f"ch{n:02d} {name}: draw {k} of {window}", flush=True)
        note = f"\nRETRY — PREVIOUS ATTEMPT FAILED (MUST FIX FIRST): {'; '.join(same[-1]['fails'])[:600]}\n" if same and same[-1]["fails"] else ""
        output, directory = ask(calls, f"{name}-d{k}", (rendered + note + prompt[len(rendered):] + note) if note else prompt, call, agent)
        fails = checked(check, output)
        same.append({"k": k, "of": window, "dir": directory, "agent": agent, "inputs": key, "sent": sent, "fails": fails,
                     "output": files.sha(output.encode()), "located": None})
        entry["draws"].append(same[-1])
        files.save(root / "manifest.json", record)
        if not fails:
            return output
    last = same[-1]
    raise Stop(f"ch{n:02d} {name}: {len(same)} draws failed\n  " + "\n  ".join(last["fails"]))


def new(slug: str, brief_file: Path, words: int, agent: str, call=transport.send) -> Path:
    """Create the serial and draw its pitch (bible and start sheet)."""
    root, brief = folder(slug), files.read(brief_file)
    if not brief.strip() or tells.words(brief) > BRIEF_WORDS or not 1000 <= words <= 4000:
        raise ValueError(f"A brief is 1-{BRIEF_WORDS} words and a chapter 1000-4000 words")
    if not (root / "serial.json").is_file():
        root.mkdir(parents=True, exist_ok=True)
        keep(root, "brief.md", brief)
        files.save(root / "serial.json", {"words": words, "repo": files.revision(), "brief": files.sha(brief.encode())})
    elif files.load(root / "serial.json")["brief"] != files.sha(brief.encode()):
        raise Stop(f"{slug} exists with a different brief; edit its brief.md, or choose another slug")
    if not (root / "ch00" / "bible.md").is_file():
        tune = files.load(root / "tuning.json") if (root / "tuning.json").is_file() else {}
        p_parts = [("brief", "brief.md", text(root, "brief.md"))] + ([("diagnostics", "tuning.json#pitch", tune["pitch_note"])] if tune.get("pitch_note") else [])
        bible = stage(root, 0, "pitch", prompts.PITCH, p_parts,
                      lambda out: checks.hard("pitch", out, brief=brief), call, (tune.get("stage_agents") or {}).get("pitch", agent))
        sys_sec = checks.section(bible, ("System & Mechanics", "System")) or ""
        keep(root, "ch00/sheet.txt", sheet.render(sheet.start(sys_sec)))
        keep(root, "ch00/bible.md", bible)
    return root / "ch00" / "bible.md"


def _prev_had_rise(root: Path, n: int, ranks: list[str]) -> bool:
    if n <= 1:
        return False
    prev_before = sheet.read(text(root, f"ch{n - 2:02d}/sheet.txt"))
    prev_events = sheet.replay(prev_before, text(root, f"ch{n - 1:02d}/chapter.md"), ranks)[1]
    if any(e[0] in {"rise", "new"} for e in prev_events):
        return True
    rp = checks.planned(text(root, f"ch{n - 1:02d}/plan.md"))
    return bool(rp and sheet.rises(rp[1], rp[2], ranks))


def chapter(root: Path, n: int, call, agent: str, polish: bool = True) -> Path:
    """Plan, draft, polish, check, sheet replay, and report for chapter n."""
    here, last, target = f"ch{n:02d}", f"ch{n - 1:02d}", files.load(root / "serial.json")["words"]
    tune = files.load(root / "tuning.json") if (root / "tuning.json").is_file() else {}
    bt = (tune.get("beats") or {}).get("opening" if n == 1 else ("climax" if n % 6 == 0 else "middle")) or {}
    if bt:
        tune = {**tune, **bt, "stage_agents": {**(tune.get("stage_agents") or {}), **(bt.get("stage_agents") or {})},
                "diag": {**(tune.get("diag") or {}), **(bt.get("diag") or {})}}
    s_agent = lambda k: (tune.get("stage_agents") or {}).get(k, agent)  # noqa: E731
    bible, before_text = text(root, "ch00/bible.md"), text(root, f"{last}/sheet.txt")
    sys_sec = checks.section(bible, ("System & Mechanics", "System")) or ""
    ranks, before = sheet.ladder(sys_sec), sheet.read(before_text)
    need_rise = n > 1 and not _prev_had_rise(root, n, ranks)
    arc_s = ((n - 1) // 6) * 6 + 1
    arc_file = f"ch{arc_s:02d}/arc.md"
    base = [("brief", "brief.md", text(root, "brief.md")), ("bible", "ch00/bible.md", bible),
            ("sheet", f"{last}/sheet.txt", before_text)]
    previous = [("previous", f"{last}/chapter.md", text(root, f"{last}/chapter.md"))] * (n > 1)
    state = [("state", f"{last}/state.md", text(root, f"{last}/state.md"))] * (n > 1)
    if n > 6 and n == arc_s and not (root / arc_file).is_file():
        priors = [f"### Arc {k // 6 + 1} (Chapters {k}-{k + 5})\n{b}" for k in range(7, n, 6) if (b := text(root, f"ch{k:02d}/arc.md").strip())]
        prior_part = [("prior_arcs", "prior-arcs", "\n\n---\n\n".join(priors))] if priors else []
        t_arc = [("diagnostics", "tuning.json#arc", tune["arc_note"])] if tune.get("arc_note") else []
        arc_out = stage(root, n, "arc", prompts.ARC, base + prior_part + state + previous + t_arc,
                        lambda out: checks.hard("arc", out, n=n), call, (tune.get("stage_agents") or {}).get("arc", s_agent("plan")))
        keep(root, arc_file, arc_out.strip() + "\n")
    active_arc = [("arc", arc_file, text(root, arc_file))] if n > 6 and text(root, arc_file).strip() else []
    if not (root / here / "plan.md").is_file():
        if n > 2 and not (root / here / "recall.md").is_file():
            room = MAX_REQUEST - len(prompts.PLAN) - sum(len(body) + 30 for _, _, body in base + active_arc + state + previous) - 500
            arc_src = active_arc[0][2] if active_arc else (checks.section(bible, ("Opening Arc", "Arc")) or "")
            arc_beat = "\n".join(ln for ln in arc_src.splitlines() if re.search(rf"(?:^\s*[-*]*\s*\**{n}[.):]|\bchapter\s+{n}\b)", ln, re.I))
            query = (arc_beat + "\n" if arc_beat else "") + state[0][2] + "\n" + previous[0][2][-recall.PASSAGE:]
            keep(root, f"{here}/recall.md", recall.recall(root, n, query, room))
        earlier = [("recall", f"{here}/recall.md", text(root, f"{here}/recall.md"))]
        momentum = [("diagnostics", "progression-cadence",
                     "The previous chapter had no numeric sheet progression. This chapter MUST earn a tangible "
                     "numeric or rank Rise on the status sheet (such as a Level up, stat/attribute gain, pool "
                     "expansion, Rank advance, or tracked skill count increase) with a satisfying on-page payoff.")] * need_rise
        t_plan = [("diagnostics", "tuning.json#plan", tune["plan_note"])] if tune.get("plan_note") else []
        output = stage(root, n, "plan", prompts.PLAN,
                       base + active_arc + state + [p for p in earlier if p[2].strip()] + previous + momentum + t_plan,
                       lambda out: checks.hard("plan", out, n=n, ranks=ranks, before=before, need_numeric_rise=need_rise),
                       call, s_agent("plan"))
        state_out, plan_out = checks.split(output)
        keep(root, f"{here}/state.md", state_out)
        keep(root, f"{here}/plan.md", plan_out)
    plan = text(root, f"{here}/plan.md")
    rise_plan = checks.planned(plan)
    check_ch = lambda out: checks.hard(  # noqa: E731
        "chapter", checks.normalize(out)[0], raw=out, target=target, n=n, before=before, ranks=ranks, rise_plan=rise_plan)
    if not (root / here / "draft.md").is_file():
        if (root / here / "chapter.md").is_file() and (root / here / "final.md").is_file():
            keep(root, f"{here}/draft.md", checks.normalize(text(root, f"{here}/final.md"))[0])
        else:
            tail = [("state", f"{here}/state.md", text(root, f"{here}/state.md")), ("plan", f"{here}/plan.md", plan)]
            room = min(3500, MAX_REQUEST - len(prompts.DRAFT) - sum(len(b) + 30 for _, _, b in base + active_arc + previous + tail) - 400)
            rec = recall.recall(root, n, plan, room) if n > 2 and room >= recall.PASSAGE else ""
            t_draft = [("diagnostics", "tuning.json#draft", tune["draft_note"])] if tune.get("draft_note") else []
            parts = base + active_arc + ([("recall", f"{here}/plan.md#recall", rec)] if rec else []) + previous + tail + t_draft
            raw = stage(root, n, "draft", prompts.DRAFT, parts, check_ch, call, s_agent("draft"))
            files.write(root / here / "final.md", raw)
            keep(root, f"{here}/draft.md", checks.normalize(raw)[0])
    draft_body = text(root, f"{here}/draft.md")
    draft_shape = tells.shape(draft_body) if polish else None
    if not (root / here / "chapter.md").is_file():
        if polish:
            dw = tells.words(draft_body)
            notes = tells.diagnose(draft_body, draft_shape, cfg={**(tune.get("diag") or {}), "trim": dw > round(1.30 * target)})
            if n >= 4 and len(echoes := tells.cross_echoes(draft_body, [text(root, f"ch{k:02d}/chapter.md") for k in range(max(1, n - 10), n)])) >= 2:
                notes.append("Cross-chapter pet-phrase echo: replace sensory/body/prop/wardrobe crutches reused across earlier chapters ("
                             + ", ".join(f"{p!r} x{c}" for p, c in echoes[:5])
                             + ") with fresh scene-specific detail (keep canonical item names if plot-required, but vary physical sensations, character/wardrobe tags, closing motifs, and System-flash phrasing).")
            if tune.get("polish_note"):
                notes.append(tune["polish_note"])
            replayed, bmap = sheet.replay(before, draft_body, ranks)[1], {sheet.key(k): v for k, v in before.items()}
            for kind, lbl, old, new, _ in replayed:
                if kind == "fall" and sheet.rises(new, bmap.get(sheet.key(lbl), new), ranks) and not re.search(r"unspent|point|burden|heat|load|fatigue|stress|corrupt", lbl, re.I):
                    notes.insert(0, f"Continuity check: STATUS SHEET had [{lbl}: {bmap.get(sheet.key(lbl), old)}] but draft drops it to {new}. "
                                    "If unintentional (not an explicit curse/debuff in PLAN), restore the STATUS SHEET value/max.")
            changed = {sheet.key(e[1]) for e in replayed}
            br_text = "\n".join(m[1] for m in sheet.STATUS.finditer(draft_body))
            missed = [lbl for lbl, raw in before.items() if sheet.key(lbl) not in changed and raw.strip().isdecimal()
                      and re.search(rf"\+\d+\s+{re.escape(lbl)}\b", br_text, re.I)]
            if missed:
                notes.insert(0, f"Continuity check: draft grants +N to {', '.join(missed)} inside a summary notice without printing "
                                f"standalone [{missed[0]}: new] lines—print each changed STATUS SHEET label on its own [Label: value] line.")
            ratio = (0.945 if n % 6 == 0 else 0.925) if dw > round(2.25 * target) else (0.955 if dw > round(1.80 * target) else (1.02 if dw > round(1.30 * target) else 1.25))
            trim_cap = max(round(1.35 * target), round(dw * ratio))
            if dw > round(1.30 * target):
                lo, hi = max(target, round(dw * tune.get("trim_lo", 0.68))), max(round(1.15 * target), round(dw * tune.get("trim_hi", 0.80)))
                notes.insert(0, f"Draft is long ({dw}w vs {target}w target): priority #1 is cutting length by ~20-35% (cut ~{max(200, dw - hi)}-{max(350, dw - lo)}w into ~{lo}-{hi}w; hard cap {trim_cap}w)—in EVERY paragraph, cut ~1 in 4 sentences and tighten stacked description, recap, and blow-by-blow beats (do NOT add scenes or expand) while keeping every plot event and System line.")
            elif dw < round(0.80 * target):
                notes.insert(0, f"Draft is short ({dw}w vs {target}w target): deepen sensory detail, character banter, and buildcraft reflection by ~20% to reach {round(0.85 * target)}-{round(1.15 * target)}w.")
            if tune.get("story_first", True):
                must = [x for x in notes if x.startswith(("Draft is ", "Continuity check:")) or x == tune.get("polish_note")]
                skip = ("Too few ordinary 'was'", "Too rarely using the everyday conjunction 'but'", "Low comma/clause flow", "Voice reads overly stripped", "Diction reads overly stripped")
                high = ("multiple dialogue speakers", "AI-tic", "Cross-chapter pet-phrase", "trailing ', -ing'", "melodramatic speech tags", "hyphenated compounds", "similes", "unnecessary non-progression numbers", "crutches", "hardware props", "overly long/ornate", "stiff/formal", "streak", "fragmented", "too dense")
                pool = [x for x in notes if x not in must and not x.startswith(skip)]
                craft = sorted(pool, key=lambda x: next((i for i, h in enumerate(high) if h in x), len(high)))[:4]
                diag = "\n".join([f"- {line}" for line in (must + craft)] or [
                    "- Focus on vivid voice, crisp active verbs, sharp character dialogue, and tight continuity."])
            else:
                ds = draft_shape
                summary = (f"- Current draft rhythm ({dw}w vs {target}w target): para_med {ds['para_median']:.0f}w (target 26-38w), "
                           f"para>=50w {ds['para_ge50_share']:.0%} (target 20-35%), sent_med {ds['median']:.0f}w (target 11-13w), "
                           f"comma {ds['comma_1k']:.0f}/1k (target ~55), ly {ds['ly_1k']:.1f}/1k (target 6-18), word_len {ds['word_len']:.2f} (target ~4.45), "
                           f"dash {ds['dash_1k']:.1f}/1k (target <4), was {ds['was_1k']:.1f}/1k (target ~20-30), but {ds['but_1k']:.1f}/1k (target ~5-7), "
                           f"ing {ds['ing_1k']:.1f}/1k (target <9), hyph {ds['hyph_1k']:.1f}/1k (target <6), inter {ds['inter_1k']:.1f}/1k (free indirect thought), "
                           f"quest {ds['quest_1k']:.1f}/1k (dialogue ?), simile {ds['simile_1k']:.1f}/1k (target <4), contr {ds['contr_1k']:.1f}/1k (target ~15), "
                           f"props {ds['prop_1k']:.1f}/1k (target <2), hype {ds['hype_1k']:.1f}/1k (target <4).")
                diag = "\n".join([summary] + ([f"- {line}" for line in notes] if notes else [
                    "- All rhythm and voice metrics are inside Top-15 RoyalRoad ranges; preserve paragraph breaks and focus on vivid voice, dialogue spark, and continuity."]))
            parts = [("voice", "ch00/bible.md#voice", checks.voice_reference(bible)), ("sheet", f"{last}/sheet.txt", before_text),
                     ("state", f"{here}/state.md", text(root, f"{here}/state.md")), ("plan", f"{here}/plan.md", plan),
                     ("diagnostics", f"{here}/diagnostics", diag), ("draft", f"{here}/draft.md", draft_body)]
            check_pol = lambda out: check_ch(out) + ([f"length: {pw}w exceeds polish trim cap {trim_cap}w (draft {dw}w — cut at least {pw - trim_cap + 200}w by dropping ~1 in 4 sentences and tightening verbose beats in every scene)"] if trim_cap and (pw := tells.words(out)) > trim_cap else [])  # noqa: E731
            polished = stage(root, n, "polish", prompts.POLISH, parts, check_pol, call, s_agent("polish"))
            keep(root, f"{here}/chapter.md", checks.normalize(polished)[0])
        else:
            keep(root, f"{here}/chapter.md", draft_body)
    body, raw = text(root, f"{here}/chapter.md"), text(root, f"{here}/final.md")
    keep(root, f"{here}/sheet.txt", sheet.render(sheet.replay(before, body, ranks)[0]))
    files.write(root / here / "report.md", f"# {checks.title(plan, 'plan')}\n\n" + checks.report(
        body, raw=raw, target=target, n=n, plan=plan, bible=bible, before=before, ranks=ranks,
        usage=usage(root, n), normalized=checks.normalize(raw)[1], draft_shape=draft_shape if polish else None))
    return root / here / "report.md"


def next_chapters(slug: str, count: int, agent: str, call=transport.send, polish: bool = True):
    """Yields each chapter's report as it is finished, so a later stop never hides earlier chapters."""
    root = folder(slug)
    if not (root / "ch00" / "bible.md").is_file():
        raise Stop(f"{slug} has no pitch yet; run: new {slug} --brief FILE")
    if not 1 <= count <= MAX_CHAPTERS:
        raise ValueError(f"-n is 1 to {MAX_CHAPTERS}")
    for _ in range(count):
        yield chapter(root, done(root) + 1, call, agent, polish=polish)


def redraw(slug: str, start: int) -> Path:
    """Move chapter `start` and every later one (0: the pitch too) to attempts/<utc>/. Nothing is deleted."""
    root = folder(slug)
    moving = [p for p in sorted(root.glob("ch[0-9][0-9]")) if int(p.name[2:]) >= start]
    if not moving:
        raise Stop(f"{slug} has nothing at or after ch{start:02d}")
    record, stamp = manifest(root), files.utc()
    aside = next(p for i in range(1000) if not (p := root / "attempts" / (stamp + f"-{i}" * bool(i))).exists())
    aside.mkdir(parents=True)
    files.save(aside / "manifest.json", record)
    for path in reversed(moving):
        path.rename(aside / path.name)
        record["stages"] = {k: v for k, v in record["stages"].items() if not k.startswith(path.name + "/")}
        record["files"] = {k: v for k, v in record["files"].items() if not k.startswith(path.name + "/")}
        files.save(root / "manifest.json", record)
    return aside


def status(slug: str | None = None) -> str:
    roots = [folder(slug)] if slug else sorted(p for p in (files.home() / "serials").glob("*") if p.is_dir())
    out = []
    for root in roots:
        n, record = done(root), manifest(root)
        words = sum(tells.words(text(root, f"ch{i:02d}/chapter.md")) for i in range(1, n + 1))
        rows = totals([files.load(p) for p in root.glob("ch[0-9][0-9]/calls/*/receipt.json")])
        out.append(f"{root.name}: {n} chapters, {words} words, {rows['calls']} calls, "
                   f"{rows['input_tokens'] + rows['output_tokens']} tokens")
        for name, entry in record["stages"].items():
            if entry["draws"] and all(draw["fails"] for draw in entry["draws"]):
                out += [f"  {name}: draw {len(entry['draws'])} failed"]
                out += [f"    {fail}" for fail in entry["draws"][-1]["fails"]]
        out += [f"  hand-edited: {name}" for name, sha in record["files"].items()
                if (root / name).is_file() and files.digest(root / name) != sha]
        out += [f"  lock held: {text(root, 'lock/holder').strip()}"] * (root / "lock").exists()
        step = f"next {root.name}" if (root / "ch00" / "bible.md").is_file() else f"new {root.name} --brief FILE"
        out.append(f"  next: python -m litharness {step}")
    return "\n".join(out) or f"no serials under {files.home() / 'serials'}"
