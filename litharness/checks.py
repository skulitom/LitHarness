"""Deterministic checks and prose craft reports. Hard checks guard structure, POV, sheet integrity
and length; craft diagnostics feed the polish pass and report.md."""
from __future__ import annotations

from collections import Counter
import re

from . import sheet, tells

# Narrow mundane-drudgery lexicon (inert report; never blocks fantasy economy, guilds or bounties).
MONEY_WORDS = (
    "rent", "rents", "rented", "renting", "rental", "landlords?", "tenants?", "leases?", "mortgages?",
    "paychecks?", "payday", "overdraft", "creditors?", "evictions?", "unpaid")
INSTITUTIONAL = ("probation", "paperwork", "clerks?", "inspectors?", "invoices?", "ledgers?", "tax")
ADMIN_WORDS = (*MONEY_WORDS, *INSTITUTIONAL)
LABELS = ("Title|Rise|Ladder|Start|Blurb|Protagonist|Hook|Arc Beat|Opening Arc|Where|Held|"
          "Skills & Build|So far|Scenes|Progression|Ending")
BIBLE = (
    ("Blurb", ("Blurb", "Listing")), ("Protagonist & Voice", ("Protagonist & Voice", "Protagonist", "Person")),
    ("The Hook & Progression Engine", ("The Hook & Progression Engine", "Hook & Progression Engine", "Hook", "Exception")),
    ("System & Mechanics", ("System & Mechanics", "System")), ("World, Scale & Mystery", ("World, Scale & Mystery", "World")),
    ("Cast", ("Cast", "People")), ("Opening Arc", ("Opening Arc", "Arc")))
STATE = (("Where", ("Where",)), ("Held", ("Held",)), ("Open", ("Open",)), ("So far", ("So far",)))
PLAN = (("Arc Beat", ("Arc Beat", "Opening")), ("Scenes", ("Scenes", "Movements")),
        ("Progression", ("Progression", "Options")), ("People", ("People",)), ("Ending", ("Ending",)))
ARC = (("Premise Anchor & Stakes", ("Premise Anchor & Stakes", "Premise Anchor")),
       ("Core Cast & Trajectories", ("Core Cast & Trajectories", "Core Cast")),
       ("Seeds & Payoffs", ("Seeds & Payoffs",)), ("6-Chapter Roadmap", ("6-Chapter Roadmap", "Roadmap")))


def lexicon(*words: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I)


MONEY = lexicon(*MONEY_WORDS)
PITCH_MONEY = lexicon(*MONEY_WORDS, *INSTITUTIONAL)
ADMIN = lexicon(*ADMIN_WORDS)
LEAK = re.compile(
    rf"^[ \t>*_]*(?:#.*|={{3,}}.*|(?:{LABELS})[*_]*[ \t]*:.*|"
    r"(?:Chapter|CHAPTER|Scene|SCENE)[ \t]+(?:\d+|[IVXL]+\b|(?i:one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty))\b.*)$", re.M)
SCHEMA = re.compile(r"\b(?:Arc Beat|Opening Arc|Protagonist & Voice|Progression Engine|STATUS SHEET)\b")
META = re.compile(
    r"\b(?:(?:polished|rewritten|revised|complete)\s+chapter|chapter\s+draft|forbidden\s+words|"
    r"editorial\s+notes?|prose\s+diagnostics|word[- ]count\s*:|"
    r"let['’]s\s+(?:restart|replace|rewrite|make\s+sure\s+we|check\s+our)\b|"
    r"actual\s+output|output\s+block|still\s+in\s+thinking|(?:—|--|\()\s*wait,\s*(?:skip|avoid|not|never|no)\b|"
    r"(?:the|in|from)\s+chapter\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b|"
    r"here\s+is\s+the\s+(?:polished|revised|rewritten|complete)\b)", re.I)
FIRST = re.compile(r"\b(?:I|[Mm]e|[Mm]y|[Mm]yself|[Ww]e|[Uu]s|[Oo]ur|[Oo]urs|[Oo]urselves)\b")
RISE = re.compile(r"^[ \t>*_-]*(?:[`*]*Rise[`*]*[ \t]*:[`*]*[ \t]*)+[`*]*([^:\n`]+?)[`*]*[ \t]*:[ \t]*(.+?)[ \t]*(?:->|→)[ \t]*(.+?)[ \t]*\|"
                  r"[ \t]*(?:scenes?|movements?)[ \t]*(\d+(?:[ \t]*[-–][ \t]*\d+)?)[ \t]*\|[ \t]*(.*?)[ \t]*$", re.M | re.I)
DISCOVERY = re.compile(r"^[ \t>*_-]*(?:[`*]*Rise[`*]*[ \t]*:[`*]*[ \t]*)+[`*]*Discovery[`*]*[ \t]*\|[ \t]*(?:scenes?|movements?)[ \t]*"
                       r"(\d+(?:[ \t]*[-–][ \t]*\d+)?)[ \t]*\|[ \t]*(.*?)[ \t]*$", re.M | re.I)
ROW = re.compile(r"^([ \t]*)((?:[-*]|\**\d+[.)])[ \t]+)?\S", re.M)
OVERCHARGE = re.compile(r"\b(?:redline|overload\w*|overcharg\w*|overheal\w*|overheat\w*|overclock\w*|overpressur\w*|overdriv\w*|over[\s-]?draw\w*|overflow\w*|overrun\w*|pinch\w*|ruptur\w*|exceed\w*|surging|boosted|temp)\b", re.I)
OVERCHARGE_LABEL = re.compile(r"\b(?:strain|heat|load|burden|stress|corrupt\w*|overdraw|pressure|fracture)\b", re.I)


def around(text: str, start: int, end: int) -> str:
    """The sentence (or line) holding text[start:end], on one line."""
    left = max(text.rfind(mark, 0, start) for mark in ".!?\n") + 1
    ends = [i for i in (text.find(mark, end) for mark in ".!?\n") if i >= 0]
    return " ".join(text[left:min(ends, default=len(text)) + 1].split())


def hits(pattern: re.Pattern[str], text: str) -> list[tuple[str, str]]:
    return [(m.group().lower(), around(text, m.start(), m.end())) for m in pattern.finditer(text)]


def money(text: str, stage: str = "chapter") -> list[tuple[str, str]]:
    return hits(PITCH_MONEY if stage == "pitch" else MONEY, text)


def section(text: str, name: str | tuple[str, ...]) -> str | None:
    names = (name,) if isinstance(name, str) else name
    for candidate in names:
        found = re.search(rf"^##[ \t]*\**{re.escape(candidate)}\**[ \t]*:?[ \t]*$(.*?)(?=^#{{1,2}}(?!#)|^===|\Z)",
                          text, re.M | re.S | re.I)
        if found:
            return found[1].strip()
    return None


def items(body: str | None) -> int:
    rows, marks = "".join("m" if m else "u" for _, m in ROW.findall(body or "")), [i for i, m in ROW.findall(body or "") if m]
    return rows.count("u") if re.match("u+m+u", rows) else marks.count(min(marks, key=len)) if marks else len(rows)


def title(text: str, stage: str) -> str:
    found = re.search(r"^#[ \t]+(.+)$" if stage == "pitch" else r"^[ \t>*_-]*(?:#+[ \t]*)?Title\**[ \t]*:\**[ \t]*(.+)$",
                      text, re.M)
    return found[1].strip(" *") if found else ""


def leak(text: str, whole_title: bool = False, brief: str = "") -> list[str]:
    meta_src = tells.narration(text) if (not whole_title and META.search(text)) else text
    found = [m.group().strip() for m in LEAK.finditer(text)] + [
        around(text, m.start(), m.end()) for m in SCHEMA.finditer(text) if m.group().lower() not in brief.lower()] + [
        around(meta_src, m.start(), m.end()) for m in META.finditer(meta_src)]
    if not whole_title:
        paras, seen = tells._paragraphs(text), set()
        for pair in zip(paras, paras[1:]):
            if pair[0] != pair[1] and len(pair[0]) + len(pair[1]) >= 120 and pair in seen:
                found.append(f"duplicated passage: {pair[0][:80]}")
                break
            seen.add(pair)
    return [f"leak: {quote}" for quote in dict.fromkeys(found)]


def person(raw: str) -> list[str]:
    """First-person narration outside dialogue, italicized thoughts and System lines."""
    told = tells.narration(raw)
    found = [m for m in FIRST.finditer(told)
             if m.group() != "I" or not re.search(r"[a-z,;] [A-Z]\w* $", told[max(0, m.start() - 60):m.start()])]
    rate = 1000 * len(found) / max(tells.words(raw), 1)
    quotes = " | ".join(dict.fromkeys(around(told, m.start(), m.end()) for m in found[:6]))
    return [f"person: {rate:.1f} first-person words per 1k in narration: {quotes}"] if rate > 2.5 else []


def planned(plan: str) -> tuple[str, ...] | None:
    """Returns (label, old, new, scene, act) for a tracked Rise, or None for a Discovery/missing Rise."""
    found = RISE.search(plan)
    return found.groups() if found else None


def first_rise(events: list[tuple], known: bool) -> int | None:
    return next((e[4] for e in events if e[0] == "rise" or (known and e[0] == "new")), None)


def rise(chapter: str, n: int, before: dict, ranks: list[str], rise_plan=None) -> list[str]:
    """Chapter 1 must bring the System onto the page; a numeric/rank planned Rise must land on the page."""
    (after, events), fails = sheet.replay(before, chapter, ranks), []
    if n == 1 and not sheet.STATUS.search(chapter):
        fails.append("rise: chapter 1 has no System bracket line")
    if rise_plan and (wanted_val := sheet.value(rise_plan[2], ranks)) is not None:
        wanted, rk = sheet.order(rise_plan[2], ranks), sheet.key(rise_plan[0])
        cur, end = next((v for k, v in before.items() if sheet.key(k) == rk), None), next((v for k, v in after.items() if sheet.key(k) == rk), None)
        hit = (next((e for e in events if e[0] in {"rise", "new"} and sheet.key(e[1]) == rk and sheet.order(e[3], ranks) == wanted), None)
               or (end is not None and sheet.order(end, ranks) == wanted and (cur is None or sheet.rises(cur, end, ranks))) or None)
        if hit is None and (wanted_val[1] is not None or n == 1):
            # Pool count rise at equal max (e.g. Active Bonds: 0/1 -> 1/1) or Ch 1 awakening into Start sheet.
            hit = next((raw for lbl, raw, _ in sheet.fields(chapter)
                        if sheet.key(lbl) == rk and sheet.value(raw, ranks) == wanted_val), None)
        if hit is None and "skill" in rise_plan[0].lower():
            # Also accept enumerated skill-slot lines like [Slot 1: Tether, Skim, Bellpulse.]
            listed = [len([x for x in raw.strip(".").split(",") if x.strip()])
                      for lbl, raw, _ in sheet.fields(chapter) if "slot" in lbl.lower() or "skill" in lbl.lower()]
            if any(c >= wanted for c in listed):
                hit = True
        if hit is None and sheet.is_notice(rise_plan[0]):
            # Card-scoped rises (e.g. [Skill Rank: 3] for "Yielding Rib Skill Rank") stay off sheet.txt but satisfy Rise.
            hit = next((p for m in sheet.STATUS.finditer(chapter) for p in re.split(r"\s*\|\s*", m[1].strip())
                        if (f := sheet.FIELD.match(p)) and (sheet.key(f[1]) == rk or (sheet.is_notice(f[1]) and rk.endswith(sheet.key(f[1]))))
                        and sheet.order(f[2], ranks) == wanted), None)
        if hit is None:
            fails.append(f"rise: the planned [{rise_plan[0]}: {rise_plan[2]}] is not printed as a rise")
    return fails


def bad(label: str, raw: str, ranks: list[str], known: bool, allow_over: bool = False, ctx: str = "") -> str | None:
    parsed = sheet.value(raw, ranks)
    if parsed is None:
        return f"[{label}: {raw}] does not parse" if known else None
    if parsed[1] is not None and (parsed[1] < 1 or (parsed[0] > parsed[1] and not (allow_over and (OVERCHARGE.search(raw) or OVERCHARGE_LABEL.search(label) or OVERCHARGE.search(ctx))))):
        return f"[{label}: {raw}] is not a pool n/m with m >= 1 and n <= m"
    return None


def fields(text: str, before: dict, ranks: list[str], rise_plan=None) -> list[str]:
    """Status fields that break the sheet; allows whole numbers including 0, +N deltas, and up to sheet.CAP labels."""
    known, fails = {sheet.key(label) for label in before}, []
    for label, raw, off in sheet.fields(text):
        if rise_plan and sheet.key(label) == sheet.key(rise_plan[0]) and raw.strip() == rise_plan[1].strip():
            continue
        if sheet.DELTA.match(sheet._token(raw)):
            known |= {sheet.key(label)}
            continue
        if sheet.key(label) not in known and (p := sheet.value(raw, ranks)) and p[1] is not None and 1 <= p[1] <= 9 and not re.search(r"(?:slots?|bonds?|seats?|pool|anchor\s+load)", label, re.I):
            continue
        fails += [f"fields: {problem}"] if (problem := bad(label, raw, ranks, sheet.key(label) in known, allow_over=True, ctx=text[max(0, off - 120):off + 200])) else []
        known |= {sheet.key(label)} if sheet.value(raw, ranks) is not None else set()
    return fails + [f"fields: {len(known)} labels would pass the {sheet.CAP}-line sheet"] * (len(known) > sheet.CAP)


def pitch_shape(bible: str) -> list[str]:
    system = section(bible, ("System & Mechanics", "System")) or ""
    starts, ranks = sheet.start(system), sheet.ladder(system)
    fails = [f"'## {label}' is missing or empty" for label, aliases in BIBLE if not section(bible, aliases)]
    fails += ["no '# Title' line"] * (not title(bible, "pitch"))
    fails += ["Ladder names fewer than 3 ranks"] * (len(ranks) < 3)
    fails += [f"Start has {len(starts)} fields, not 1-12"] * (not 1 <= len(starts) <= 12)
    fails += [f"Start {problem}" for key, raw in starts.items() if (problem := bad(key, raw, ranks, True))]
    fails += [f"bible is {tells.words(bible)} words, over 2500"] * (tells.words(bible) > 2500)
    fails += ["inline self-correction leak"] * bool(re.search(r"(?:—|--|\()\s*wait,\s*(?:skip|avoid|not|never|no)\b", bible, re.I))
    return [f"pitch-shape: {problem}" for problem in fails]


def split(output: str) -> tuple[str, str] | None:
    parts = re.split(r"^[ \t]*===[ \t]*(STATE|PLAN)[ \t]*===[ \t]*$", output, flags=re.M)
    return (parts[2].strip() + "\n", parts[4].strip() + "\n") if parts[1::2] == ["STATE", "PLAN"] else None


def plan_shape(output: str, n: int, ranks: list[str], before: dict | None = None,
               need_numeric_rise: bool = False) -> list[str]:
    if not (halves := split(output)):
        return ["plan-shape: needs '=== STATE ===' then '=== PLAN ===', once each"]
    (state, plan), rise_plan, disc, before = halves, planned(halves[1]), DISCOVERY.search(halves[1]), before or {}
    scenes = re.findall(r"^[ \t]*(?:#+[ \t]+)?\**\s*(?:Scene[ \t]+)?\d+[.):]\**[ \t]+\S",
                        section(plan, ("Scenes", "Movements")) or "", re.M | re.I)
    fails = [f"'## {label}' missing" for part, defs in ((state, STATE), (plan, PLAN))
             for label, aliases in defs if section(part, aliases) is None]
    fails += ["no 'Title:' line"] * (not title(plan, "plan"))
    fails += [f"state is {tells.words(state)} words, over 1200"] * (tells.words(state) > 1200)
    plan_cap = 1500 if n > 6 and n % 6 == 1 else 1200
    fails += [f"plan is {tells.words(plan)} words, over {plan_cap}"] * (tells.words(plan) > plan_cap)
    fails += ["Open has more than 10 lines"] * (items(section(state, "Open")) > 10)
    sofar_cap = 300 if n <= 12 else 450
    fails += [f"So far runs past {sofar_cap} words"] * (tells.words(section(state, "So far") or "") > sofar_cap)
    fails += [f"Scenes has {len(scenes)} numbered scenes, expected 2-5"] * (not 2 <= len(scenes) <= 5)
    if rise_plan:
        grew = sheet.rises(rise_plan[1], rise_plan[2], ranks)
        cur = {sheet.key(k): v for k, v in before.items()}.get(sheet.key(rise_plan[0]))
        if not rise_plan[4]:
            fails.append("'Rise: Label: old -> new | scene k | act' lacks its act")
        elif need_numeric_rise and grew is None:
            fails.append(f"'{rise_plan[2]}' is not a numeric value or bible Ladder rank ({', '.join(ranks)}); use a concrete numeric stat/pool-cap Rise (e.g. Mana: 40/100 -> 40/160) or an exact Ladder rank")
        elif grew is False:
            fails.append(f"the Rise {rise_plan[1]} -> {rise_plan[2]} does not rise")
        elif cur is not None and sheet.rises(cur, rise_plan[2], ranks) is False and not (n == 1 and grew and sheet.value(cur, ranks) == sheet.value(rise_plan[2], ranks)):
            fails.append(f"the Rise {rise_plan[0]}: {rise_plan[2]} does not rise past current sheet value {cur}")
    elif need_numeric_rise:
        fails.append("missing numeric/rank 'Rise: Label: old -> new | scene k | act' (no back-to-back Discovery-only chapters)")
    elif not disc or not disc[2].strip():
        fails.append("missing 'Rise: Label: old -> new | scene k | act' or 'Rise: Discovery | scene k | what'")
    return [f"plan-shape: {problem}" for problem in fails]


def length(chapter: str, target: int) -> list[str]:
    count = tells.words(chapter)
    return [f"length: {count} words for a {target}-word target"] if not 0.60 * target <= count <= 2.80 * target else []


def arc_shape(text: str, n: int) -> list[str]:
    fails = [f"'## {label}' is missing or empty" for label, aliases in ARC if not section(text, aliases)]
    fails += [f"arc roadmap is {tells.words(text)} words, over 900"] * (tells.words(text) > 900)
    road = section(text, ("6-Chapter Roadmap", "Roadmap")) or ""
    hits_n = sum(bool(re.search(rf"(?:^\s*[-*]*\s*\**{k}[.):]|\bchapter\s+{k}\b)", road, re.M | re.I)) for k in range(n, n + 6))
    fails += [f"roadmap covers only {hits_n}/6 chapters ({n}-{n + 5})"] * (hits_n < 4)
    return [f"arc-shape: {problem}" for problem in fails]


def hard(stage: str, text: str, *, raw: str = "", target: int = 2400, n: int = 1, before=None,
         ranks=(), rise_plan=None, brief: str = "", need_numeric_rise: bool = False) -> list[str]:
    """Every hard failure for one stage's output, each with its located quote."""
    before, ranks = before or {}, list(ranks)
    if stage == "arc":
        return arc_shape(text, n)
    fails = leak(title(text, stage), whole_title=True, brief=brief) if stage != "chapter" else leak(text)
    if stage != "chapter":
        return fails + (pitch_shape(text) if stage == "pitch"
                        else plan_shape(text, n, ranks, before, need_numeric_rise=need_numeric_rise))
    return (fails + person(raw or text) + rise(text, n, before, ranks, rise_plan)
            + fields(text, before, ranks, rise_plan) + length(text, target))


def normalize(raw: str) -> tuple[str, dict]:
    """Clean chapter markdown while preserving em-dashes and grouping contiguous System blocks."""
    body, counts = raw.replace("\r\n", "\n").strip(), {}
    body, counts["title"] = re.subn(r"\A#[ \t]+.*(?:\n|\Z)", "", body)
    body, counts["quotes"] = re.subn(r"^[ \t]*>[ \t]*(\[[^\[\]\n]+\])[ \t]*$", r"\1", body, flags=re.M)
    body, counts["ticks"] = re.subn(r"`([^`\n]+)`", r"\1", body)
    body, counts["bold"] = re.subn(r"(?<!\*)\*\*([^*\n]+)\*\*(?!\*)", r"\1", body)
    body, counts["sys_gaps"] = re.subn(r"(^[ \t]*\[[^\[\]\n]+\])[ \t]*\n\n+(?=[ \t]*\[)", r"\1\n", body, flags=re.M)
    body, counts["breaks"] = re.subn(r"^[ \t]*(?:[*\-_~=][ \t]*){3,}$", "***", body, flags=re.M)
    body = re.sub(r"\*\*\*(?:\s*\n\s*\*\*\*)+", "***", body).strip()
    return re.sub(r"\A\*\*\*\s*|\s*\*\*\*\Z", "", body).strip() + "\n", counts


def rate(count: int, text: str) -> str:
    return f"{count} ({1000 * count / max(tells.words(text), 1):.1f}/1k)"


def voice_reference(bible: str) -> str:
    """Compact Voice, Hook, System, and Cast excerpt from the bible for the polish pass."""
    keep = ("Protagonist & Voice", "The Hook & Progression Engine", "System & Mechanics", "Cast")
    return "\n\n".join(f"## {n}\n{b}" for n, a in BIBLE if n in keep and (b := section(bible, a)))


def report(chapter: str, *, raw: str = "", target: int = 2400, n: int = 1, plan: str = "", bible: str = "",
           before=None, ranks=(), usage: str = "", normalized: dict | None = None,
           draft_shape: dict | None = None) -> str:
    """report.md: full industry-benchmarked craft profile, sheet events, and usage."""
    before, ranks, count = before or {}, list(ranks), tells.words(chapter)
    low, high = round(0.80 * target), round(1.30 * target)
    out = [f"- len-band: {count} words" + ("" if low <= count <= high else f", outside {low}-{high}")]
    s, located = tells.shape(chapter), tells.locate(chapter)
    prose_w = max(tells.words(" ".join(tells._paragraphs(chapter))), 1)
    rates = {f: 1000.0 * len(located[f]) / prose_w for f in tells.CEILINGS}
    out.append(
        f"- rhythm (vs Top-15 RR med): para_med {s['para_median']:.0f}w (26), para>=50w {s['para_ge50_share']:.0%} (24%), "
        f"para<=12w {s['para_le12_share']:.0%} (30%), streak {s['short_para_streak']}; "
        f"sent_med {s['median']:.0f}w (11), sent<=5w {s['short_share']:.0%} (25%), sent>=20w {s['long_sent_share']:.0%} (19%)")
    out.append(
        f"- voice (vs Top-15 RR med): dialogue {s['dlg_share']:.0%} (12%), interiority {s['inter_1k']:.1f}/1k (4.7), "
        f"contractions {s['contr_1k']:.1f}/1k (17), exclaim {s['excl_1k']:.1f}/1k (1.8), quest {s['quest_1k']:.1f}/1k (6.0), "
        f"comma {s['comma_1k']:.0f}/1k (58), ly {s['ly_1k']:.1f}/1k (18), start_art {s['start_article']:.0%} (10%), "
        f"word_len {s['word_len']:.2f} (4.50), dash {s['dash_1k']:.1f}/1k (0.6), was {s['was_1k']:.1f}/1k (26), "
        f"but {s['but_1k']:.1f}/1k (6.6), ing {s['ing_1k']:.1f}/1k (5.9), hyph {s['hyph_1k']:.1f}/1k (2.9), simile {s['simile_1k']:.1f}/1k (3.0), props {s['prop_1k']:.1f}/1k (0.2), hype {s['hype_1k']:.1f}/1k (1.2), beneath/beside {s['spatial_1k']:.1f}/1k (0.2), while/without {s['glue_1k']:.1f}/1k (1.9)")
    if draft_shape:
        d = draft_shape
        out.append(
            f"- polish-delta: para_med {d['para_median']:.0f}->{s['para_median']:.0f}, sent_med {d['median']:.0f}->{s['median']:.0f}, "
            f"comma {d['comma_1k']:.0f}->{s['comma_1k']:.0f}, word_len {d['word_len']:.2f}->{s['word_len']:.2f}, "
            f"dash {d['dash_1k']:.1f}->{s['dash_1k']:.1f}, was {d['was_1k']:.1f}->{s['was_1k']:.1f}, "
            f"but {d['but_1k']:.1f}->{s['but_1k']:.1f}, ing {d['ing_1k']:.1f}->{s['ing_1k']:.1f}, "
            f"hyph {d['hyph_1k']:.1f}->{s['hyph_1k']:.1f}, simile {d['simile_1k']:.1f}->{s['simile_1k']:.1f}, "
            f"contr {d['contr_1k']:.1f}->{s['contr_1k']:.1f}, props {d['prop_1k']:.1f}->{s['prop_1k']:.1f}, "
            f"hype {d['hype_1k']:.1f}->{s['hype_1k']:.1f}")
    out.append("- tells: " + ", ".join(f"{f} {r:.1f}/{tells.CEILINGS[f]}" for f, r in rates.items()))
    out += [f"  - {f}: {q[:140]}" for f in [*[k for k, r in rates.items() if r > tells.CEILINGS[k]], "long"] for q in located[f][:3]]
    for note in tells.diagnose(chapter, s, located):
        out.append(f"- craft-note: {note}")
    found = hits(ADMIN, chapter)
    if found:
        tally = ", ".join(f"{w} x{k}" for w, k in Counter(w for w, _ in found).most_common())
        out.append(f"- bureaucracy (chapter): {rate(len(found), chapter)} {tally}")
    after, events = sheet.replay(before, chapter, ranks)
    first = first_rise(events, bool(before))
    out.append(f"- sheet: {sum(e[0] == 'rise' for e in events)} rises, {sum(e[0] == 'new' for e in events)} new, "
               f"first at word {tells.words(chapter[:first]) if first is not None else 'none'}; {len(after)} labels")
    out += [f"  - {e[0]} {e[1]}: {e[2] + ' -> ' if e[2] else ''}{e[3]}" for e in events]
    out += ["  - no status line"] * (not sheet.STATUS.search(chapter))
    out += [f"- normalized: {normalized}"] * bool(normalized)
    out += [f"- usage: {usage}"] * bool(usage)
    return "\n".join(out) + "\n"
