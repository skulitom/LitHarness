"""The status sheet: `[Label: value]` lines printed on the page, read back by code. Nothing is
extracted from prose. A value is a whole number, a Ladder name (its 1-based rank) or a pool n/m."""
from __future__ import annotations

import re

STATUS = re.compile(r"^[ \t>]*\[([^\[\]\n]+)\][ \t\r]*$", re.M)
FIELD = re.compile(r"^\s*([^:\[\]]+?)\s*(?:(?<!\d):|:(?!\d))\s*(\S.*?)\s*$")
POOL = re.compile(r"^(\d+)\s*/\s*(\d+)$")
DELTA = re.compile(r"^\+(\d+)$")
ENTITY_CARD = re.compile(
    r"^\s*(?:monster|enemy(?!\s+(?:sigil|skill|spell|ability))|creature|beast|boss(?=\s*(?::|(?:stage|chamber|room|encounter|unit|fight|event|detected|appeared|slain)\b))|"
    r"target(?=\s*(?::|(?:status|info|appraisal|profile|sheet|scan|unit|identified|detected|locked)\b))|prey(?!\s+(?:grade|overcome|consumed|devoured|absorbed)\b)|dungeon(?=\s*(?::|(?:core|gate|floor|level|stage|room|sanctuary|alert|notice)\b)))\b", re.I)
KILL_BANNER = re.compile(r"\b(?:slain|killed|defeated|cleared|eliminated|vanquished|neutralized|destroyed|liquidated)\b", re.I)
STATS_UPDATED = re.compile(r"^\s*(?:attributes?|stats?)\s+(?:updated|allocated|increased|gained)\s*:\s*(.+)$", re.I)
STAT_ITEM = re.compile(r"^([A-Za-z][A-Za-z ]{1,24}?)\s*(?::\s*|\s+)(?:\d+(?:\s*/\s*\d+)?\s*(?:->|→|=>)\s*)?(\d+(?:\s*/\s*\d+)?)$")
SKILL_INLINE = re.compile(
    r"^\s*(?:skill\s*(?::|(?:acquired|seed|unlocked|upgraded|card|taken|gained|learned|claimed)\b)|title\s+(?:earned|acquired|unlocked)\b|reward\b)", re.I)
ITEM_CARD = re.compile(
    r"^\s*(?:kill\s+confirmed|core\s+fusion|core(?=\s*:)|enchantment|spell[\s-]engine|destiny[\s-]card|destiny\s+invoked|card|"
    r"(?:(?:recognized|binding|scored|formal|official|sanctioned)\s+)?(?:contest|bout|duel)|(?:(?:rank|class|guild|promotion)\s+)?trial(?!\s*(?::\s*)?(?:\w+\s+)?(?:complete|completed|cleared|passed|won)\b|\s+(?:condition|feat|result|reward|summary)\b)|"
    r"quest(?!\s*(?::\s*)?(?:complete|completed|cleared)\b)|objective|"
    r"(?:artifact|relic|trophy|item|catalyst|consumable|weapon|armor|armour|equipment)"
    r"(?!\s+(?:consumed|absorbed|used|activated|bound|equipped|updated|retained|recognized|accepted|claimed|verified|destroyed|shattered|broken|fractured|lost|expended|audit|audited|harvested|logged|acquired|seated)\b))\b", re.I)
CARD_EXIT = re.compile(
    r"(?:^\s*(?:status|character|sheet|(?:rank|stat|attribute)\s+(?:breakthrough|up|promotion|advance(?:d|ment)?|increase(?:d)?|gain(?:ed)?|ascension)\b|"
    r"(?:[a-z]+\s+){0,2}(?:trial|quest|contest|bout|duel)(?:\s+[a-z]+)?\s+(?:complete|completed|cleared|passed|won))|\b(?:threshold|milestone|stage)\s+(?:complete|completed|cleared|passed|won))\b", re.I)
HERO_PROGRESS = re.compile(r"^\s*(?:level(?:\s+(?:up|gained))?|unspent\s+points?)\s*:", re.I)
LEVEL_BANNER = re.compile(r"(?:^\s*|[-—–;]\s*)level\s+up\b.*(?:\blevel\s+|(?:->|→|=>|:)\s*)(\d+)\b", re.I)
RANK_BANNER = re.compile(
    r"^\s*rank\s+(?:up|promotion|advance(?:d|ment)?|breakthrough|ascension)\b"
    r"(?:.*(?:->|→|=>)\s*([^\[\]\n]+)|[^:\n]*:\s*([A-Za-z][A-Za-z0-9'-]*(?:\s+[A-Za-z0-9'-]+)?[!.]?))$", re.I)
NOTICE_KEYS = frozenset(
    "requiredrank reward reach duration cooldown range type skillrank grade tier rarity effect description note "
    "warning notice notification alert error invalidanchor target targets targetgrade targetrank monstergrade slotcapacity levelup "
    "experience xp requirement requirements condition source harvest contribution prey preygrade preyovercome breakthrough breakthroughachieved "
    "titlebenefit disputeresolved skilltaken promotion rankup temporaryclaim skillimpression humanallocation "
    "streetroute escortdesignationrequired streetpassage currentskillretained skillsafterinstallation "
    "storedmana storedcharge storedenergy uses contestants originworld docket clause case policy voucher scale clearance authority fury carapace chargemomentum".split())
NOTICE_SUFFIX = tuple(
    "cost required remaining remainingthiscontest awarded gained available anchored cleared claimed complete "
    "completed resolved reached locked triggered activated detected breached reduced increased restored decreased "
    "updated recovery stabilized breakthrough durability surging spiking rising falling ascended expanded extended "
    "upgraded evolved elimination eliminations threatgrade threatrank consumed absorbed regenerated recovered "
    "replenished refilled surviving opened compatibility attached records population earned spent expended initiated skillrank skilllevel household bid increase decrease credited elapsed custody full broken applied drain drained claimants burn siphoned expenditure penalty surcharge scaled value fee logged lost grade bleed deducted stacks charges crossed paid suffered".split())
CAP = 24


def key(label: str) -> str:
    return re.sub(r"[^a-z0-9]", "", label.lower())


def is_notice(label: str) -> bool:
    k = key(label)
    return (k in NOTICE_KEYS or k.startswith(("recommended", "skillrank", "target")) or k.endswith(NOTICE_SUFFIX)
            or (k not in {"strain", "leverage"} and k.endswith(("strain", "leverage"))) or "." in label
            or bool(re.search(r"\b(?:cost|award)\b", label, re.I)) or len(label) > 32 or len(label.split()) > 4)


def ladder(bible: str) -> list[str]:
    """Rank names, lowest first: the Ladder line up to its first sentence end, parentheticals dropped."""
    found = re.search(r"^[\s>*-]*\**Ladder\**[ \t]*:[ \t]*(.+)$", bible, re.M | re.I)
    line = re.sub(r"\([^)]*\)", "", found[1]).split(". ")[0] if found else ""
    names = re.split(r"\s*(?:,|;|->|→|>|\|)\s*(?:(?:and|or|then)\s+)?|\s+(?:and|or|then)\s+", line)
    return [name.strip(" .*`") for name in names if name.strip(" .*`")]


def _token(raw: str) -> str:
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", raw.strip().strip("*`"))
    if re.search(r"(?:->|→|=>)", cleaned):
        cleaned = re.split(r"\s*(?:->|→|=>)\s*", cleaned)[-1]
    return re.split(r"\s*(?:,\s|[—–(;]|\s-\s)", cleaned, maxsplit=1)[0].strip(" .!)")


def value(raw: str, ranks: list[str]) -> tuple[int, int | None] | None:
    """(number, pool size or None for a plain value), or None when it is not a value. An annotation after
    the value ('3, Holdfast, Gill', '3 (two active)') is the System's gloss, not part of the value."""
    raw = _token(raw)
    pool = POOL.match(raw)
    if pool:
        return int(pool[1]), int(pool[2])
    if raw.isdecimal():
        return int(raw), None
    names = [key(name) for name in ranks]
    return (names.index(key(raw)) + 1, None) if key(raw) in names else None


def order(raw: str, ranks: list[str]) -> int | None:
    """What a sheet replay compares: pools by their size, everything else by its number."""
    parsed = value(raw, ranks)
    return None if parsed is None else parsed[0] if parsed[1] is None else parsed[1]


def rises(old_raw: str, new_raw: str, ranks: list[str]) -> bool | None:
    """Whether new_raw rises over old_raw (pools rise on larger max, or higher count at equal max)."""
    old, new = value(old_raw, ranks), value(new_raw, ranks)
    if new is None:
        return None
    if old is None:
        return new[0] > 0 or (new[1] is not None and new[1] > 0)
    if old[1] is not None and new[1] is not None:
        return new[1] > old[1] or (new[1] == old[1] and new[0] > old[0])
    return (new[1] or new[0]) > (old[1] or old[0])


def fields(text: str, known: set[str] | frozenset[str] = frozenset()) -> list[tuple[str, str, int]]:
    """(label, raw value, offset) for hero status lines shaped Label: value, skipping Skill/Item/Enemy cards."""
    out, card, offset, block_start, block_hero, block_bare = [], "", 0, 0, False, False
    for line in text.splitlines(keepends=True):
        m = STATUS.match(line.rstrip("\r\n"))
        if not m:
            block_start, block_hero, block_bare = len(out), False, False
            if line.strip():
                card = ""
        else:
            inner = m[1].strip()
            if ENTITY_CARD.match(inner) and not KILL_BANNER.search(inner):
                card = "entity"
            elif ITEM_CARD.match(inner):
                card = "" if "|" in inner else "item"
            elif SKILL_INLINE.match(inner) or (KILL_BANNER.search(inner) and not CARD_EXIT.search(inner)):
                card, block_hero = "" if re.match(r"^\s*(?:notice|note|alert|warning)\s*:", inner, re.I) else "skill", block_hero or bool(KILL_BANNER.search(inner))
            elif re.match(r"^\s*#?\d+[.)]\s+", inner):
                pass
            else:
                for part in re.split(r"\s*\|\s*", inner):
                    if card != "entity" and (lvl := LEVEL_BANNER.search(part)):
                        card, block_hero = "", True
                        out.append(("Level", lvl[1], offset))
                    elif card != "entity" and (rnk := RANK_BANNER.match(part)):
                        card, block_hero = "", True
                        out.append(("Rank", (rnk[1] or rnk[2]).strip(), offset))
                    elif card != "entity" and (upd := STATS_UPDATED.match(part)):
                        card, block_hero = "", True
                        for item in re.split(r"\s*[,;]\s*", upd[1]):
                            if (pair := STAT_ITEM.match(item.strip())) and not is_notice(pair[1]):
                                out.append((pair[1].strip(), pair[2], offset))
                    elif CARD_EXIT.search(part) or (card == "item" and HERO_PROGRESS.match(part)):
                        card, block_hero = "", True
                        if (field := FIELD.match(part)) and not is_notice(field[1]):
                            out.append((field[1], field[2], offset))
                    elif field := FIELD.match(part):
                        if not block_hero and key(field[1]).endswith(("targetgrade", "targetrank", "monstergrade", "preygrade", "threatgrade", "threatrank")):
                            if block_bare:
                                del out[block_start:]
                            card = "entity"
                        if (card in {"item", "entity"} and key(field[1]) in known and POOL.match(_token(field[2])) and key(field[1]) not in {"health", "hp", "mana", "mp", "stamina"}) or (
                                card == "item" and key(field[1]) in {"effect", "description", "trait", "passive", "function", "ability", "cost", "costapplied"}) or (
                                card == "skill" and key(field[1]) == "skillrank") or (
                                card == "entity" and (key(field[1]) in {"reward", "cost", "costapplied"} or (key(field[1]) in {"effect", "warning"} and re.search(r"[+-]\d+|\b(?:drain|overdraw|cost|burn|pool)\b", field[2], re.I)))):
                            card = ""
                        if card == "skill" and (key(field[1]) != "rank" or re.search(r"->|→|=>", field[2])) and not is_notice(field[1]):
                            card = ""
                        lbl = (re.sub(r"\s+(?:permanently\s+)?(?:reduced|decreased|increased|raised|lowered|restored|updated|burned|drained)$", "", field[1], flags=re.I)
                               if re.search(r"->|→|=>", field[2]) else field[1])
                        if not card and not is_notice(lbl):
                            out.append((lbl, field[2], offset))
                    elif not card:
                        if "|" in inner:
                            break
                        block_bare = True
        offset += len(line)
    return out


def start(bible: str) -> dict[str, str]:
    """The bible's `Start:` fields, which become the chapter-0 sheet (stops at the first prose/heading line after it)."""
    found = re.search(r"^[\s>*-]*\**Start\**(?:\s*\([^)\n]*\))?\s*:(.*)$", bible, re.M | re.I)
    if not found:
        return {}
    out, seen = {}, False
    for line in [found[1]] + bible[found.end():].splitlines():
        s = line.strip()
        if not s:
            continue
        brackets = re.findall(r"\[([^\[\]\n]+)\]", s)
        if not brackets:
            if seen and s.startswith("```"):
                break
            if seen or re.match(r"^(?:#|[A-Za-z][\w ]*:)", s):
                break
            continue
        if seen and any(ITEM_CARD.match(b) or ENTITY_CARD.match(b) or re.match(
                r"^\s*(?:inscription|class\s+awakened|enemy\s+sigil|refinement|dispute|skill)\b", b, re.I)
                for b in brackets):
            break
        for inner in brackets:
            if pair := FIELD.match(inner):
                out[pair[1]] = pair[2]
                seen = True
    return out


def read(text: str) -> dict[str, str]:
    return {f[1]: f[2] for m in STATUS.finditer(text) if (f := FIELD.match(m[1])) and not is_notice(f[1])}


def render(sheet: dict[str, str]) -> str:
    return "".join(f"[{label}: {raw}]\n" for label, raw in sheet.items())


def replay(sheet: dict[str, str], text: str, ranks: list[str]) -> tuple[dict[str, str], list[tuple]]:
    """Each label takes its last printed value. Events are (kind, label, old, new, offset) with kind
    rise, fall or new; a label printed unparseable stays a System notice and changes nothing."""
    current, events, names = dict(sheet), [], {key(label): label for label in sheet}
    for label, raw, offset in fields(text, set(names)):
        k = key(label)
        if k not in names and k.startswith(("current", "max")) and (base := k[7 if k.startswith("current") else 3:]) in names:
            k = base
        if m := DELTA.match(_token(raw)):
            name = names.setdefault(k, label)
            prev = value(current[name], ranks) if name in current else None
            if prev is not None and prev[1] is not None:
                continue
            raw = str((prev[0] if prev is not None else 0) + int(m[1]))
        parsed = value(raw, ranks)
        if parsed is None:
            continue
        now = parsed[0] if parsed[1] is None else parsed[1]
        if k not in names and (re.match(r"^(?:ally|companion|second|rival|npc|warden|captain)\b", label, re.I) or (re.search(r"[—–]\s*[A-Za-z]", raw) and not re.search(r"(?:->|→|=>)", raw)) or (parsed[1] is not None and (parsed[0] > parsed[1] or (parsed[1] <= 9 and not re.search(r"(?:slots?|bonds?|seats?|pool|anchor\s+load)", label, re.I))))):
            continue
        name = names.setdefault(k, label)
        before = order(current[name], ranks) if name in current else None
        # Ignore isolated enemy-appraisal rank flashes jumping >2 Ladder tiers (e.g. Spark -> Apex).
        if ranks and key(_token(raw)) in {key(r) for r in ranks} and before is not None and abs(now - before) > 2:
            continue
        prev_v = value(current[name], ranks) if name in current else None
        if prev_v is not None and prev_v[1] is not None and parsed[1] is None and _token(raw).isdecimal():
            now, stored = max(parsed[0], prev_v[1]), f"{parsed[0]}/{max(parsed[0], prev_v[1])}"
        else:
            stored = (_token(raw) if re.search(r"(?:->|→|=>|\(\s*[+-]\d|[—–])", raw) or parsed[1] is not None
                      else raw.rstrip(" .!"))
        if name not in current:
            events.append(("new", name, None, stored, offset))
        elif now != before:
            events.append(("rise" if before is None or now > before else "fall", name, current[name], stored, offset))
        current[name] = stored
    return current, events
