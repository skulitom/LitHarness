"""Prose craft diagnostics and AI-tell counter benchmarked against top RoyalRoad LitRPG prose.
Speech, italics and System lines are masked for narrator-only tells; rhythm metrics read prose paragraphs."""
from __future__ import annotations

from collections import Counter
import re
from statistics import mean, median

WORD = re.compile(r"\b\w+(?:['’\-]\w+)*\b")
LONG_WORDS, SHORT_WORDS, CHAIN_ANDS = 40, 5, 3
CEILINGS: dict[str, float] = {"antithesis": 1.0, "paradox": 0.4, "the_way": 0.8, "echo": 1.2, "chained_and": 0.8}
PATTERNS: dict[str, re.Pattern[str]] = {
    "antithesis": re.compile(
        r"^(?:not|no)\s+(?:a|an|the|one|just)\s+\w[^.!?\n]{0,45}[.!?\n]\s*(?:a|an|the|just|only|it|he|she|they)\b"
        r"|\b(?:was|were)\s+not\s+(?:a|an|the|just|merely|only)\s+\w+[^.;:\n]{0,35}[.,;—]\s*(?:it|he|she|they)\s+(?:was|were)\b"
        r"|\b(?:wasn|weren|didn)['’]t\s+(?:a|an|the|just|merely|only)\s+\w+[^.;:\n]{0,35}[.,;—]\s*(?:it|he|she|they)\b", re.I),
    "paradox": re.compile(
        r"\b(\w{4,})\b[^.;:]{0,40}\b(?:without|not)\b[^.;:]{0,25}\b\1\b|\bnot (?:a|an|the) "
        r"\w+(?:['’]s)?[,;] (?:a|an|the|that['’]s|it['’]s|just|but) \w+", re.I),
    "the_way": re.compile(
        r"(?<!\bon )(?<!\bin )(?<!\bby )(?<!\bback )(?<!\ball )(?<!\bout )(?<!\bdown )(?<!\bup )(?<!\balong )(?<!\bagainst )\bthe way (?:he|she|they|you|i|we|it|a|an|the|somebody|people|everybody|nobody)\b", re.I),
}
_TOKEN = re.compile(r"[A-Za-z][A-Za-z'’]*")
_CHAIN_AND = re.compile(r"(?<!^)(?<!-)(?<!\bhundred )(?<!\bthousand )\band\b(?!-)", re.I)
_STOP = frozenset(
    "that this with from they them their there then than were when what have been into over your "
    "will would could about which where while after before because zero four five seven eight nine "
    "eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty "
    "fifty sixty seventy eighty ninety hundred thousand percent".split())
_SENTENCE = re.compile(
    r"\S.*?(?:(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)"
    r"(?:(?<!\.\.)[.!?]|(?<=\.\.)\.(?=[\"”’')\]*]*\s+[A-Z\"“*]))[\"”’')\]*]*(?=\s)|\Z)", re.S)
_PARAGRAPH = re.compile(r"\n[ \t]*\n")
_MACHINE = re.compile(r"[ \t>]*\[(?:.*\][ \t]*$|[A-Z]+\])")
_SPEECH = re.compile(r'["“][^"“”\n]*(?:["”]|$)')
_ITALIC = re.compile(r"\*{1,3}[^*\n]+?\*{1,3}|(?<!\w)_[^_\n]+?_(?!\w)")
_INTERIOR = re.compile(
    r"\b(?:thought|wondered|reali[sz]ed|knew|felt|remembered|wanted|hoped|feared|decided|figured|guessed|"
    r"supposed|imagined|considered|worried|suspected|believed|understood|mentally|internally)\b", re.I)
_CONTR = re.compile(
    r"\b(?:\w+n['’]t|\w+['’](?:re|ve|ll|d|m)|(?:it|he|she|that|there|here|what|who|where|how|let)['’]s)\b", re.I)
_SPATIAL_TIC = re.compile(r"\b(?:beneath|beside)\b", re.I)
_GLUE_TIC = re.compile(r"\b(?:while|without)\b", re.I)
_LY_WORD = re.compile(r"\b[a-z]{3,}ly\b", re.I)
_PROP_TIC = re.compile(
    r"\b(?:rail|rails|brass|shelf|shelves|heel|heels|thumb|thumbs|ribs|gap|strip|seam|sideways|hauled|winch|winches|catwalk|catwalks|dais|slag|rusted)\b", re.I)
_HYPE_TIC = re.compile(
    r"\b(?:straight|jagged|blinding|crisp|humming|cleanly|snapped|roaring|sharp|razor|"
    r"heavy|glowing|pale|cracked|pulsing|smoking|flared|violently|muttered|barked|hissed|rasped|spat|grunted|snarled|whipped|slick|brutal|lethal|"
    r"violet|crimson|obsidian|sapphire|cobalt|amber|scarlet|indigo|shrieked|shrieking|sternum|furious|furiously|breathless|fierce|scorched)\b", re.I)
_DASH = re.compile(r"—|--")
_WAS = re.compile(r"\b(?:was|were|had)\b", re.I)
_BUT = re.compile(r"\bbut\b", re.I)
_CONTRAST = re.compile(r"(?:\b(?:though|instead|however|although|despite)\b|(?<!better )\byet\b|\bstill,)", re.I)
_NEG = re.compile(r"\b(?:didn['’]t|wasn['’]t|couldn['’]t|wouldn['’]t|tried|barely|almost|never)\b", re.I)
_ING_TAIL = re.compile(
    r",\s+(?!(?:nothing|something|everything|anything|morning|evening|ceiling|building|warning|"
    r"opening|clearing|landing|training|footing|lightning|ring|king|wing|thing|spring|string)\b)[a-z]{3,}ing\b", re.I)
_HYPH = re.compile(r"\b[a-z]{3,}-[a-z]{2,}(?:-[a-z]{2,})*\b")
_HYPH_OK = frozenset(
    "one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty seventy eighty ninety hundred "
    "half well high low long short full dead self non pre re co ex mid anti sub un single double triple multi bare waist chest knee fist palm point level follow brand".split())
_SIMILE = re.compile(r"(?<!would )(?<!could )(?<!should )(?<!to )\b(?:like|as if|as though)\b", re.I)
_PROSE_NUM = re.compile(
    r"\b(?:\d+|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty|forty|fifty|sixty|hundred)"
    r"(?:[\s\-]+(?:paces?|feet|foot|inches?|yards?|miles?|steps?|seconds?|minutes?|hours?|days?|nights?|weeks?|months?|years?|"
    r"coppers?|silvers?|golds?|slugs?|coins?|pounds?|tons?|heartbeats?|spans?|arches?|floors?|wards?|gates?|piers?|docks?))\b"
    r"|\b(?:arch|viaduct|span|bay|dock|pier|gate|house|vat|ward|floor|lane|shelf|rack|berth)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|fifteen)\b", re.I)
_CRUTCH = re.compile(
    r"\b(?:for one \w+ (?:second|instant|heartbeat|moment)|so (?:hard|fast|badly|tight|loud) (?:his|her|he|she|it|the)\b|"
    r"whole damn|do a damn thing|planted (?:his|her) boots|sitting at \d+|breath\s+(?:caught|hitched)|flush\s+crept\s+up|color\s+drained|"
    r"(?:slow|wild|sharp|feral|reckless|fierce|cold|wicked|wolfish|grim|crooked|tight|thin|savage|mean|bloody|ugly)(?:,\s*\w+)?\s+(?:grin|smile|thrill)|"
    r"(?:grin|smile)\s+(?:spread|broke|died|vanished|faded|split|stretched|widened|thinned|tightened|tugged|pull(?:ed|ing)?|tug(?:ged|ging)?|curv(?:ed|ing)?)|"
    r"(?:stomach|gut|throat|chest|jaw)\s+(?:tightened|dropped|knotted|sank|clenched)|eyes\s+(?:widened|narrowed|went\s+wide)|"
    r"(?:tasting|tasted|taste\s+of|smell\s+of|mouth\s+full\s+of)\s+copper|copper\s+(?:flooded|filled|pooled|coated)\s+(?:his|her)|"
    r"white-hot\s+(?:pain|agony|fire|light|fury|rage|heat|terror)|(?:quiet|silence)\s+(?:rushed\s+back|descended|fell\s+over)|"
    r"went\s+(?:strangely|eerily|unnaturally|deadly)\s+(?:quiet|still|silent)|didn['’]t\s+wait|(?:wasn|weren|didn)['’]t\s+[^.!?\n]{2,50},\s+but)\b"
    r"|\?\s+(?:It\s+had\s+to\s+be|No\.\s+None\s+of\s+it|Of\s+course\s+(?:not|it\s+was)|Maybe\s+not|Not\s+a\s+chance|Hardly)\b|\b(?:weren['’]t\s+they|wasn['’]t\s+it|didn['’]t\s+he|didn['’]t\s+she|couldn['’]t\s+it)\?", re.I)
_ARTICLES = frozenset({"the", "a", "an"})
_ECHO_STOP = frozenset(
    "the a an and or but of in on at to for with from by into onto over under off out up down as "
    "he she they him her them it its his their my our your this that these those was were had have has "
    "been is are not no all one two three could would should will can may might must before after until "
    "while when where what who which than then just only even still back away again said asked told "
    "went came took gave made kept left stood looked stared turned stepped pulled pushed reached both "
    "other another every each more most some many much very too also here there".split())
_ECHO_TOK = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
_SPEAKER_SWITCH = re.compile(
    r'["“][^"“”\n]{2,}["”][^"“”\n]{1,90}\b(?:asked|said|replied|called|whispered|muttered|snapped|yelled|shouted|added|answered)\b'
    r'[^"“”\n]{0,90}["“][^"“”\n]{2,}["”][^"“”\n]{1,90}\b(?:asked|said|replied|called|whispered|muttered|snapped|yelled|shouted|added|answered)\b', re.I)


def words(text: str) -> int:
    return len(WORD.findall(text))


def _paragraphs(text: str) -> list[str]:
    """Non-empty prose paragraphs, System lines and scene breaks excluded."""
    def machine(line: str) -> bool:
        s = line.strip()
        if not s or s == "***":
            return True
        up = sum(map(str.isupper, s))
        return (up >= 10 and (lo := sum(map(str.islower, s))) * 4 < up and up + lo >= 12) or bool(_MACHINE.match(line))

    page = "\n".join("" if machine(line) else line for line in text.splitlines())
    return [part.strip() for part in _PARAGRAPH.split(page) if part.strip()]


def sentences(text: str) -> list[str]:
    """Sentences in reading order: paragraphs on blank lines, then after . ! or ? and whitespace."""
    return [m.group() for p in _paragraphs(text) for m in _SENTENCE.finditer(p) if words(m.group())]


def _cut(match: re.Match[str]) -> str:
    rest = match.string[match.end():].lstrip()
    ended = match.group().rstrip("\"“”*_ ")[-1:] in (".", "!", "?")
    return "\n\n" if ended and (not rest or rest[0].isupper()) else " "


def narration(text: str) -> str:
    """Text without speech, italics or System lines; a cut sentence end stays a boundary."""
    kept: list[str] = []
    for paragraph in _paragraphs(text):
        cut = _ITALIC.sub(_cut, _SPEECH.sub(_cut, paragraph))
        kept += [" ".join(part.split()) for part in _PARAGRAPH.split(cut) if part.strip()]
    return "\n\n".join(kept)


def _hide(match: re.Match[str]) -> str:
    return "\0" * len(match.group())


def locate(text: str) -> dict[str, list[str]]:
    """Family -> located sentences/paragraphs carrying it, verbatim, in order."""
    found: dict[str, list[str]] = {family: [] for family in (*CEILINGS, "long")}
    for paragraph in _paragraphs(text):
        masked = _ITALIC.sub(_hide, _SPEECH.sub(_hide, paragraph))
        plain_para = " ".join(masked.replace("\0", " ").split())
        if PATTERNS["antithesis"].search(plain_para):
            found["antithesis"].append(paragraph)
        for match in _SENTENCE.finditer(paragraph):
            (a, b), sentence = match.span(), match.group()
            told = " ".join(masked[a:b].replace("\0", " ").split())
            hits = [f for f in ("paradox", "the_way")
                    if (pm := PATTERNS[f].search(told)) and (f != "paradox" or not pm[1] or pm[1].lower() not in _STOP)]
            if masked[a:b].count("\0") * 2 <= b - a:
                tokens = [token.lower() for token in _TOKEN.findall(sentence)]
                content = Counter(t for t in tokens if len(t) >= 4 and t not in _STOP)
                whole = {"echo": len(tokens) >= 6 and sum(n >= 2 for n in content.values()) >= 2,
                         "chained_and": any(len(_CHAIN_AND.findall(p.strip().lstrip('"\'“‘* '))) >= CHAIN_ANDS for p in re.split(r"[;—]", sentence)),
                         "long": words(sentence) > LONG_WORDS}
                hits += [family for family, hit in whole.items() if hit]
            for family in hits:
                found[family].append(sentence)
    return found


def rates(text: str) -> dict[str, float]:
    total, found = max(words(" ".join(_paragraphs(text))), 1), locate(text)
    return {family: 1000.0 * len(found[family]) / total for family in CEILINGS}


def over(text: str) -> list[str]:
    return [family for family, rate in rates(text).items() if rate > CEILINGS[family]]


def shape(text: str) -> dict:
    """Prose rhythm and craft profile compared against Top 15 RoyalRoad LitRPG benchmarks."""
    paras = _paragraphs(text)
    prose = " ".join(paras)
    ws = WORD.findall(prose)
    total_w = max(len(ws), 1)
    p_lens = [words(p) for p in paras]
    s_list = [m.group() for p in paras for m in _SENTENCE.finditer(p) if WORD.search(m.group())]
    s_lens = [words(s) for s in s_list]
    # Longest run of non-dialogue short (<=14 words) paragraphs: detects staccato micro-paragraphing
    streak = best_streak = 0
    for p, n in zip(paras, p_lens):
        if n <= 14 and not p.lstrip().startswith(('"', "“")):
            streak += 1
            best_streak = max(best_streak, streak)
        else:
            streak = 0
    dlg_w = sum(words(m.group()) for p in paras for m in _SPEECH.finditer(p))
    starts = [s.split()[0].lower().strip('"\'“”‘’*(') for s in s_list if s.split()]
    ing_hits = [m.group().strip() for m in _ING_TAIL.finditer(prose)]
    hyph_hits = [w for w in _HYPH.findall(prose) if w.split("-", 1)[0].lower() not in _HYPH_OK]
    num_hits = [m.group().strip() for m in _PROSE_NUM.finditer(prose)]
    hype_hits = [w.lower() for w in _HYPE_TIC.findall(prose)]
    narr_s = [m.group() for p in paras for m in _SENTENCE.finditer(_SPEECH.sub(_cut, p)) if WORD.search(m.group())]
    plain_s = [s for s in narr_s if 10 <= words(s) <= 28 and s[0].isupper()]
    return {
        "long": [s for s, n in zip(s_list, s_lens) if n > LONG_WORDS],
        "median": float(median(s_lens)) if s_lens else 0.0, "sent_mean": float(mean(s_lens)) if s_lens else 0.0,
        "short_share": sum(n <= SHORT_WORDS for n in s_lens) / (len(s_lens) or 1),
        "long_sent_share": sum(n >= 20 for n in s_lens) / (len(s_lens) or 1),
        "para_median": float(median(p_lens)) if p_lens else 0.0, "para_mean": float(mean(p_lens)) if p_lens else 0.0,
        "para_ge50_share": sum(n >= 50 for n in p_lens) / (len(p_lens) or 1),
        "para_le12_share": sum(n <= 12 for n in p_lens) / (len(p_lens) or 1),
        "short_para_streak": best_streak, "dlg_share": dlg_w / total_w,
        "inter_1k": 1000.0 * len(_INTERIOR.findall(prose)) / total_w, "contr_1k": 1000.0 * len(_CONTR.findall(prose)) / total_w,
        "excl_1k": 1000.0 * prose.count("!") / total_w, "quest_1k": 1000.0 * prose.count("?") / total_w,
        "comma_1k": 1000.0 * prose.count(",") / total_w, "semi_1k": 1000.0 * prose.count(";") / total_w,
        "spatial_1k": 1000.0 * len(_SPATIAL_TIC.findall(prose)) / total_w, "glue_1k": 1000.0 * len(_GLUE_TIC.findall(prose)) / total_w,
        "ly_1k": 1000.0 * len(_LY_WORD.findall(prose)) / total_w, "prop_1k": 1000.0 * len(_PROP_TIC.findall(prose)) / total_w,
        "hype_1k": 1000.0 * len(hype_hits) / total_w, "hype_top": Counter(hype_hits).most_common(12),
        "dash_1k": 1000.0 * len(_DASH.findall(prose)) / total_w,
        "was_1k": 1000.0 * len(_WAS.findall(prose)) / total_w, "but_1k": 1000.0 * len(_BUT.findall(prose)) / total_w,
        "was_ex": ([s[:95] for s in plain_s if not _WAS.search(s) and _ING_TAIL.search(s)]
                   + [s[:95] for s in plain_s if not _WAS.search(s) and not _ING_TAIL.search(s)])[:3],
        "but_ex": ([s[:95] for s in plain_s if not _BUT.search(s) and _CONTRAST.search(s)]
                   + [s[:95] for s in plain_s if not _BUT.search(s) and not _CONTRAST.search(s) and _NEG.search(s)])[:3],
        "ing_hits": ing_hits, "ing_1k": 1000.0 * len(ing_hits) / total_w,
        "hyph_hits": hyph_hits, "hyph_1k": 1000.0 * len(hyph_hits) / total_w,
        "num_hits": num_hits, "num_1k": 1000.0 * len(num_hits) / total_w,
        "simile_1k": 1000.0 * len(_SIMILE.findall(prose)) / total_w, "crutches": [m.group() for m in _CRUTCH.finditer(prose)],
        "start_article": sum(w in _ARTICLES for w in starts) / (len(starts) or 1),
        "word_len": float(mean(len(w) for w in ws)) if ws else 0.0,
        "multi_speaker": sum(bool(_SPEAKER_SWITCH.search(p)) for p in paras),
    }


def diagnose(text: str, s: dict | None = None, located: dict | None = None, cfg: dict | None = None) -> list[str]:
    """Actionable craft diagnostics for the polish pass, calibrated on Top-50 3rd-person RoyalRoad prose."""
    s, located, c, notes, n_words = s or shape(text), located or locate(text), cfg or {}, [], words(text)
    add = notes.append
    if s["para_median"] < 18 or (s["para_ge50_share"] < 0.10 and s["para_median"] < 24) or s["para_le12_share"] > 0.48:
        add(f"Paragraphs are too fragmented (median {s['para_median']:.0f}w, {s['para_le12_share']:.0%} <=12w, {s['para_ge50_share']:.0%} >=50w vs top-genre ~26-34w median). Merge short narration beats into varied 20-80w paragraphs and add brief action beats to bare dialogue while keeping every new speaker on their own paragraph.")
    elif s["para_median"] > 48 or s["para_ge50_share"] > 0.52:
        add(f"Paragraphs are too dense (median {s['para_median']:.0f}w, {s['para_ge50_share']:.0%} >=50w vs top-genre ~26-34w median). Split unbroken 90+ word walls into varied 20-80w paragraphs and keep every speaker on a new paragraph.")
    if s["multi_speaker"] > 0:
        add(f"Found {s['multi_speaker']} paragraph(s) with multiple dialogue speakers combined. Split so every speaker change starts a new paragraph.")
    if s["short_para_streak"] >= 5:
        add(f"Found a streak of {s['short_para_streak']} consecutive short non-dialogue paragraphs. Eliminate staccato one-liner chains except for rare dramatic punch.")
    if s["median"] < 9.0 or s["short_share"] > 0.36 or s["long_sent_share"] < 0.13:
        add(f"Sentence cadence is overly clipped (median {s['median']:.0f} words, {s['short_share']:.0%} <=5 words, {s['long_sent_share']:.0%} >=20 words vs 3rd-person genre ~18%+). Weave flowing 20-35 word multi-clause sentences with 'when'/'as'/'before' openers, relative clauses, and natural commas.")
    elif (s["median"] > 13.5 or s["long_sent_share"] > 0.30 or s["short_share"] < 0.075) and n_words >= 600:
        add(f"Sentences run overly long/ornate or even (median {s['median']:.0f}w, {s['short_share']:.0%} <=5w, {s['long_sent_share']:.0%} >=20w vs 3rd-person genre ~11-13w median, ~12-16% <=5w). Trim stacked modifiers and weave in punchier 2-5w impact beats.")
    if s["comma_1k"] < c.get("comma_floor", 46.5) and n_words >= 600:
        need = max(15, round((54.0 - s["comma_1k"]) * n_words / 1000))
        add(f"Low comma/clause flow ({s['comma_1k']:.1f} commas/1k vs 3rd-person genre ~58/1k). Weave at least ~{need} natural commas via introductory 'When'/'As'/'Before' clauses, relative 'who'/'which' clauses, and layered ', and'/ ', but' beats.")
    if s["start_article"] > 0.155 and n_words >= 600:
        add(f"Too many sentences start with 'The/A/An' ({s['start_article']:.0%} vs genre ~10%). Vary openings with introductory 'When'/'As'/'Before' clauses, commas, character actions, and natural 'And'/'But'/'So' starts.")
    if s["semi_1k"] > 2.8 and n_words >= 400:
        add(f"Too many semicolons ({s['semi_1k']:.1f}/1k vs genre ~0.8/1k). Replace semicolon-spliced aphorisms with relaxed, natural flowing sentences using commas or conjunctions.")
    if s["spatial_1k"] > 2.5 and n_words >= 400:
        add(f"Overusing stiff spatial prepositions 'beneath'/'beside' ({s['spatial_1k']:.1f}/1k vs genre ~0.2/1k). Swap most occurrences for plain everyday words like 'under', 'next to', or 'by'.")
    if s["glue_1k"] > 4.2 and n_words >= 400:
        add(f"Repetitive 'while'/'without' clause glue ({s['glue_1k']:.1f}/1k vs genre ~1.9/1k). Vary sentence structure directly instead of chaining clauses with 'while' and 'without'.")
    if s["ly_1k"] < c.get("ly_floor", 5.0) and n_words >= 600 and not c.get("trim"):
        need = max(5, round((9.0 - s["ly_1k"]) * n_words / 1000))
        add(f"Voice reads overly stripped/terse ({s['ly_1k']:.1f} '-ly' adverbs/1k vs genre ~10-18/1k). Weave ~{need} natural framing adverbs ('actually', 'finally', 'nearly', 'barely', 'probably', 'already')—never manner-padding pairs like 'ached badly', 'flared brightly', or 'grumbled softly'.")
    elif s["ly_1k"] > 21.5 and n_words >= 600:
        add(f"Overusing '-ly' adverbs ({s['ly_1k']:.1f}/1k vs 3rd-person genre ~16-18/1k). Cut redundant '-ly' modifiers and let plain verbs carry the beat.")
    if s["word_len"] < 4.30 and n_words >= 600 and not c.get("trim"):
        add(f"Diction reads overly stripped/monosyllabic (mean word length {s['word_len']:.2f} vs 3rd-person genre ~4.50). Enrich narration with expressive fantasy/LitRPG sensory, tactical, and atmospheric vocabulary instead of bare one-syllable action verbs.")
    elif s["word_len"] > 4.65 and n_words >= 600:
        add(f"Diction reads slightly clinical/academic (mean word length {s['word_len']:.2f} vs 3rd-person genre ~4.50). Replace heavy jargon and stacked modifiers with plain, everyday storytelling words.")
    if s["inter_1k"] < 1.8 and not c.get("trim"):
        add(f"Low interiority density ({s['inter_1k']:.1f}/1k). Deepen close-third voice via free indirect thought, dry cost math, and personal memory—never spam filter openings like 'He knew...' or 'She realized...'.")
    elif s["inter_1k"] < 1.8 and c.get("trim") and n_words >= 600:
        add(f"Thin interiority ({s['inter_1k']:.1f}/1k). Replace redundant description with wry free indirect thought, dry cost math, or personal memory without adding words—never spam 'He/She knew...' or 'He/She felt...' filter verbs.")
    if s["contr_1k"] < 14.5 and n_words >= 400:
        need = max(10, round((17.0 - s["contr_1k"]) * n_words / 1000))
        add(f"Narration feels slightly stiff/formal ({s['contr_1k']:.1f} contractions/1k vs genre ~17/1k). Fold in at least ~{need} natural close-third contractions (didn't, wasn't, couldn't, wouldn't, hadn't, it's, he'd, she'd, that's, there's) in narration and thought.")
    if s["excl_1k"] == 0.0 and n_words >= 1200 and not c.get("trim"):
        add("Emotional peaks feel overly dry/restrained (zero exclamations). Let characters genuinely shout, swear, gasp, or celebrate when danger or triumph hits.")
    elif s["excl_1k"] > 5.0 and n_words >= 600:
        add(f"Too many exclamation marks ({s['excl_1k']:.1f}/1k vs genre ~1.4/1k). Save '!' for true shouts and peak moments; end normal intense beats with periods.")
    if s["quest_1k"] < 1.2 and n_words >= 1000 and not c.get("trim"):
        add(f"Low questioning in dialogue ({s['quest_1k']:.1f} '?'/1k). Let characters ask sharp spoken questions in dialogue—never inject filler rhetorical narrator questions ('Would he...?', 'Could he really...?', 'Did he even...?').")
    if s["prop_1k"] > 3.5 and n_words >= 600:
        add(f"Overusing cramped physical/hardware props ({s['prop_1k']:.1f}/1k vs genre ~0.0-0.5/1k: rail/brass/shelf/heel/thumb/ribs/gap/strip/seam/winch/catwalk/dais/slag/rusted). Zoom out to magic, mana/aura sensation, ordinary people, character eyes/voices, and the wider world.")
    if s["hype_1k"] > c.get("hype_cap", 4.5) and n_words >= 600:
        top = ", ".join(f"{w} x{c}" for w, c in s.get("hype_top", ()))
        add(f"Overusing stock dramatic modifiers/melodramatic speech tags ({s['hype_1k']:.1f}/1k vs genre ~1.2/1k; {top}). Replace most with plain 'said', quiet gestures, and everyday colors, body words, and verbs (e.g. red/purple/blue/dark stone/chest).")
    if s["dash_1k"] > 4.5 and n_words >= 600:
        add(f"Overusing em-dashes ({s['dash_1k']:.1f}/1k vs 3rd-person genre ~0.4-3/1k). Replace most mid-sentence em-dashes with natural commas, periods, or conjunctions.")
    if s["was_1k"] < c.get("was_floor", 19.0) and n_words >= 600:
        need = max(14, round((20.0 - s["was_1k"]) * n_words / 1000))
        ex = f" (e.g. from this draft: {'; '.join(repr(x) for x in s['was_ex'])})" if s.get("was_ex") else ""
        add(f"Too few ordinary 'was'/'were'/'had' verbs ({s['was_1k']:.1f}/1k vs genre ~26/1k). Rewrite ~{need} sentences with plain state ('the air was thick'), past perfect ('had already'), or natural past progressive ('was burning')—never expand contractions or stuff awkward 'while ... was -ing' clauses{ex}.")
    if s["but_1k"] < c.get("but_floor", 4.2) and n_words >= 600:
        need = max(10, round((5.8 - s["but_1k"]) * n_words / 1000))
        ex = f" (e.g. from this draft: {'; '.join(repr(x) for x in s['but_ex'])})" if s.get("but_ex") else ""
        add(f"Too rarely using the everyday conjunction 'but' ({s['but_1k']:.1f}/1k vs genre ~6.6/1k). Join ~{need} contrast pairs with ', but' or 'But ...' (e.g. 'He swung hard, but the shield held.')—never write synthetic 'wasn't/didn't X, but Y' antithesis{ex}.")
    if s["ing_1k"] > c.get("ing_cap", 4.5) and n_words >= 600:
        sample = ", ".join(dict.fromkeys(s["ing_hits"][:6]))
        add(f"Overusing trailing ', -ing' participial clauses ({s['ing_1k']:.1f}/1k vs top ~1-3/1k; e.g. {sample}). Rewrite most ', <verb>ing' action tails as direct finite verbs, two crisp sentences, or ', and'/ ', but' clauses (e.g. 'He swung, sending sparks across the stone' -> 'He swung and sent sparks across the stone.' or 'Heat hit him. Paint blistered off the wall.').")
    if s["hyph_1k"] > 7.0 and n_words >= 600:
        sample = ", ".join(dict.fromkeys(s["hyph_hits"][:8]))
        add(f"Overusing hyphenated compounds ({s['hyph_1k']:.1f}/1k vs genre ~2.0/1k; e.g. {sample}). Unpack invented noun-noun compounds ('forge-tents' -> 'forge tents', 'frost-spear' -> 'frost spear') down to ~2-4/1k; keep standard compound adjectives ('sixty-foot', 'three-mile', 'multi-core', 'full-scale', 'white-hot') and proper names intact—never strip hyphens into broken pairs like 'sixty foot'.")
    if s["simile_1k"] > 3.0 and n_words >= 600:
        add(f"Overusing 'like ...' / 'as if' similes ({s['simile_1k']:.1f}/1k vs top ~1-2/1k). Cut half the 'like ...' comparisons and state concrete sensory details directly.")
    if s["num_1k"] > c.get("num_cap", 4.5) and n_words >= 600:
        sample = ", ".join(dict.fromkeys(s["num_hits"][:6]))
        add(f"Too many unnecessary non-progression numbers ({s['num_1k']:.1f}/1k; e.g. {sample}). Save crisp numbers for stats, levels, ranks, pools, and skill costs—replace mundane distances, coin amounts, timers, and numbered places with plain sensory words ('a step back', 'a handful of coin', 'the north arch').")
    if len(s["crutches"]) >= 2:
        sample = ", ".join(repr(x) for x in s["crutches"][:6])
        add(f"Repeated stock action/facial crutches ({len(s['crutches'])} hits: {sample}). Rewrite each with fresh, specific physical or behavioral detail instead of stock grin/smile/jaw/eyes/stomach/breath tics.")
    prose_w = max(words(" ".join(_paragraphs(text))), 1)
    for fam, ceil in CEILINGS.items():
        if 1000.0 * len(located[fam]) / prose_w > ceil:
            sample = located[fam][0][:120] if located[fam] else ""
            add(f"AI-tic '{fam}' above ceiling ({len(located[fam])} hits, e.g. {sample!r}). Rewrite naturally.")
    return notes


def cross_echoes(draft: str, priors: list[str]) -> list[tuple[str, int]]:
    """Lowercase sensory/body/prop 2-3 word phrases reused from earlier chapters (narration only)."""
    def _ngrams(txt: str) -> set[str]:
        out: set[str] = set()
        for sent in re.split(r"[.!?\n;—]+", narration(txt)):
            toks = _ECHO_TOK.findall(sent)
            for k in (2, 3):
                for i in range(len(toks) - k + 1):
                    g = toks[i:i + k]
                    if any(w[0].isupper() or "'" in w or "’" in w for w in g):
                        continue
                    lo = [w.lower() for w in g]
                    if lo[0] in _ECHO_STOP or lo[-1] in _ECHO_STOP or sum(len(w) >= 4 and w not in _ECHO_STOP for w in lo) < 2:
                        continue
                    out.add(" ".join(lo))
        return out

    if len(priors) < 2:
        return []
    p_sets, need = [_ngrams(p) for p in priors], (3 if len(priors) >= 5 else 2)
    hits = sorted(((p, c) for p in _ngrams(draft) if (c := sum(p in s for s in p_sets)) >= need),
                  key=lambda x: (-x[1], -len(x[0]), x[0]))
    kept: list[tuple[str, int]] = []
    for p, c in hits:
        if not any(p in kp for kp, _ in kept):
            kept.append((p, c))
    return kept[:6]
