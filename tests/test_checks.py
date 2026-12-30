import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from litharness import __main__ as cli, checks, files, sheet

ROOT = Path(__file__).resolve().parents[1]
OPENING = ROOT / "experiments" / "2026-09-27-opening"
LITE = checks.normalize(files.read(OPENING / "lite" / "chapter.md"))[0]

BIBLE = """# One Slot, Endless Sky
## Blurb
When the System merges Earth with a continent of sky-islands, everyone receives one Skill Slot.
Elias Venn gets a glitched Slot with no upper limit—and a hunger for every broken synergy he can find.
## Protagonist & Voice
Elias Venn, 26, a former wind-turbine climber with a wry, analytical streak and a habit of poking
things that say DO NOT TOUCH. His voice is conversational, reactive, and sharp under pressure.
## The Hook & Progression Engine
One Slot that holds unlimited skills without overwriting. Early utility skills stack into absurd
mobility and combat combos, checked by real stamina ceilings and deadlier sky-island predators.
## System & Mechanics
Crisp translucent blue windows with clean skill cards and witty achievement tags.
Ladder: Iron, Bronze, Silver, Gold
Start:
[Rank: Iron]
[Level: 1]
[HP: 100/100]
[Stamina: 60/60]
[Slots: 1/1]
[Installed Skills: 0]
## World, Scale & Mystery
A shattered sky-archipelago filled with floating ruins, monster rifts, rival survivor enclaves,
and an ancient System spire humming beyond the cloud wall.
## Cast
- Jamie Venn: Elias's sharp-tongued younger brother who talks fast and improvises under fire.
- Mara Kest: A pragmatic ex-paramedic who banters dryly and never wastes a potion.
- Rook: An opportunistic rift-scavenger who knows far too much about how Slots really work.
## Opening Arc
1. Grounded opening before the sky splits, first monster clash, and discovering the glitched Slot.
2. Exploring the ruined substation plateau, fighting storm-hawks, and testing a two-skill combo.
3. Meeting Mara and Rook, learning how skill crystals trade, and uncovering the first dungeon gate.
4. Entering the Sunken Spire trial and pushing the combo past its safe limit.
5. Rival raiders ambush the exit; Elias turns trash skills into an ambush trap.
6. Boss encounter and breakthrough to Bronze rank, revealing the wider sky-sea map.
"""

PLAN = """=== STATE ===
## Where
Elias: cliffside ruin, winded, looking for Jamie.
## Held
Climbing harness, crowbar, two storm-hawk feathers.
## Skills & Build
None yet; testing his glitched Slot capacity.
## Open
- Where did Jamie land after the shift?
- What is humming inside the cloud spire?
## So far
The System arrived and lifted the coastline into floating islands.

=== PLAN ===
Title: One Slot Too Many
## Arc Beat
Chapter 1 of Opening Arc: Grounded Opening & Awakening.
## Scenes
1. Elias on the turbine catwalk before the sky fractures; his wry voice and worry for Jamie ground the scene.
2. The System lands with crisp blue windows; he grabs a utility skill crystal off a downed storm-hawk and installs it.
3. A second crystal drops from the alpha; he gambles on installing it and discovers his Slot never overwrites.
## Progression
First two skills installed and tested on the page.
Rise: Installed Skills: 0 -> 2 | scene 3 | he absorbs both imprints into his single Slot without overwriting
## People
Elias Venn, Mara Kest
## Ending
Standing on the fractured cliff with two stacking skills humming in one Slot as a dungeon gate lights up below.
"""


def with_status(text, early, late):
    paragraphs = text.split("\n\n")
    paragraphs.insert(4, early)
    paragraphs.insert(9, late)
    return "\n\n".join(paragraphs)


class DocumentTests(unittest.TestCase):
    def test_length_and_band(self):
        self.assertTrue(checks.length(LITE, 1400))  # 4065 words > 2.80*1400 (3920)
        self.assertFalse(checks.length(LITE, 2400))  # 4065 <= 2.80*2400 (6720), within RR blockbuster ceiling
        self.assertIn("outside 1920-3120", checks.report(LITE, target=2400))
        self.assertNotIn("outside", checks.report(LITE, target=3500).splitlines()[0])

    def test_normalize_preserves_em_dashes_and_fixes_breaks(self):
        raw = "# Stray Title\n\n\"Wait—\" he started with `[Gale]` and **Arc-Cleaver** (*fast*).\n\n> [Rank: Iron]\n\n[Mana: 20/24]\n\n---\n\n***\n\nShe laughed—loudly.\n"
        clean, counts = checks.normalize(raw)
        self.assertEqual(clean, '"Wait—" he started with [Gale] and Arc-Cleaver (*fast*).\n\n[Rank: Iron]\n[Mana: 20/24]\n\n***\n\nShe laughed—loudly.\n')
        self.assertEqual((counts["title"], counts["quotes"], counts["ticks"], counts["bold"], counts["sys_gaps"], counts["breaks"]), (1, 1, 1, 1, 1, 2))

    def test_rise_needs_system_in_ch1_and_honors_planned_rise(self):
        self.assertEqual(checks.rise(LITE, 1, {}, []), ["rise: chapter 1 has no System bracket line"])
        good = with_status(LITE, "[Installed Skills: 1]", "[Installed Skills: 2]")
        self.assertEqual(checks.rise(good, 1, {}, []), [])
        planned = checks.planned(PLAN)
        self.assertEqual(checks.rise(good, 1, {"Installed Skills": "0"}, [], planned), [])
        self.assertIn("not printed", checks.rise(LITE, 2, {"Installed Skills": "0"}, [], planned)[0])
        # Chapter 1 does not force the rise before the midpoint: a late rise is valid.
        late = LITE + "\n\n[Installed Skills: 2]\n"
        self.assertEqual(checks.rise(late, 1, {"Installed Skills": "0"}, [], planned), [])
        # Enumerated skill-slot lines satisfy an Installed Skills count rise.
        slot_line = LITE + "\n\n[Slot 1: Tether, Skim.]\n"
        self.assertEqual(checks.rise(slot_line, 2, {}, [], planned), [])
        # Pool fill rises like Active Bonds: 0/1 -> 1/1 are valid in plan and chapter (including Ch 1 Start-sheet match).
        bond_plan = PLAN.replace("Installed Skills: 0 -> 2", "Active Bonds: 0/1 -> 1/1")
        self.assertEqual(checks.hard("plan", bond_plan, n=1, before={"Active Bonds": "1/1"}, ranks=["Iron", "Bronze", "Silver"]), [])
        self.assertEqual(checks.rise(LITE + "\n\n[Active Bonds: 1/1]\n", 1, {"Active Bonds": "1/1"}, [], checks.planned(bond_plan)), [])
        # Card-scoped skill rank rises (e.g. [Skill Rank: Bronze]) satisfy a planned Rise without polluting sheet.txt.
        sr_plan = PLAN.replace("Installed Skills: 0 -> 2", "Skill Rank: Iron -> Bronze")
        ranks = ["Iron", "Bronze", "Silver"]
        self.assertEqual(checks.rise(LITE + "\n\n[Skill: Hinge Cut]\n[Skill Rank: Bronze]\n", 2, {}, ranks, checks.planned(sr_plan)), [])
        self.assertEqual(checks.rise(LITE + "\n\n[Skill: Hinge Cut | Skill Rank: Iron -> Bronze]\n", 2, {}, ranks, checks.planned(sr_plan)), [])
        named_sr = PLAN.replace("Installed Skills: 0 -> 2", "Yielding Rib Skill Rank: 2 -> 3")
        self.assertEqual(checks.rise(LITE + "\n\n[Skill: Yielding Rib]\n[Skill Rank: 3]\n", 7, {}, ranks, checks.planned(named_sr)), [])
        self.assertEqual(checks.planned("- **Rise:** Rise: Focus: 16 -> 17 | scene 2 | mapping the gear")[:3], ("Focus", "16", "17"))

    def test_fields_allow_zero_and_up_to_24_labels(self):
        ranks = ["Iron", "Bronze", "Silver", "Gold"]
        self.assertEqual(checks.fields("[Rank: Bronze]\n[Unspent Points: 0]\n[HP: 100/100]\n[Core: 170/170 -> 265/170 (156% Redline!)]\n[Tax-Siphon: 5/4]\n[Iron Ward: 3/1]", {"Rank": "Iron"}, ranks), [])
        for bad in ("[Rank: Copper]", "[Slots: 3/2]", "[Slots: 0/0]"):
            self.assertTrue(checks.fields(bad, {"Rank": "Iron"}, ranks), bad)
        ok_24 = "\n".join(f"[Stat{i}: {i}]" for i in range(24))
        self.assertEqual(checks.fields(ok_24, {}, ranks), [])
        too_many = "\n".join(f"[Stat{i}: {i}]" for i in range(25))
        self.assertIn("24-line sheet", checks.fields(too_many, {}, ranks)[-1])

    def test_pitch_shape(self):
        self.assertEqual(checks.hard("pitch", BIBLE), [])
        sub = BIBLE.replace("1. Grounded opening", "### Chapter 1\nGrounded opening")
        self.assertEqual(checks.hard("pitch", sub), [])
        self.assertIn("pitch-shape: '## Blurb' is missing or empty", checks.pitch_shape("# Only Title\n"))
        for old, new in (("Iron, Bronze, Silver, Gold", "Iron, Bronze"), ("[HP: 100/100]", "[HP: 120/100]")):
            self.assertTrue(checks.pitch_shape(BIBLE.replace(old, new, 1)), new)
        # Fantasy economy, guilds, bounties, and normal jobs are never blocked at pitch.
        econ = BIBLE.replace("skill crystals trade", "guild bounties, credits, and skill crystal contracts")
        self.assertEqual(checks.hard("pitch", econ), [])

    def test_plan_shape_supports_numeric_and_discovery_rise(self):
        ranks = ["Iron", "Bronze", "Silver", "Gold"]
        self.assertEqual(checks.hard("plan", PLAN, n=1, ranks=ranks), [])
        sub = PLAN.replace("1. Elias", "### 1. Elias").replace("2. The System", "### 2. The System").replace("3. A second", "### 3. A second")
        self.assertEqual(checks.hard("plan", sub, n=1, ranks=ranks), [])
        desc = PLAN.replace("0 -> 2 | scene 3", "0 -> Tether and Skim | scenes 2–3")
        self.assertEqual(checks.hard("plan", desc, n=1, ranks=ranks), [])
        disc = PLAN.replace("Rise: Installed Skills: 0 -> 2 | scene 3 | he absorbs both imprints into his single Slot without overwriting",
                            "Rise: Discovery | scene 3 | unlocks the hidden synergy between wind and anchor skills")
        self.assertEqual(checks.hard("plan", disc, n=2, ranks=ranks), [])
        self.assertTrue(checks.hard("plan", disc, n=2, ranks=ranks, need_numeric_rise=True))
        for old, new in (("Title: One Slot Too Many", ""), ("Rise: Installed Skills: 0 -> 2", "Rise: Installed Skills: 2 -> 1")):
            self.assertTrue(checks.plan_shape(PLAN.replace(old, new), 1, ranks), new)
        long_sf = PLAN.replace("floating islands.", "floating islands. " + "word " * 340)
        self.assertTrue(checks.plan_shape(long_sf, 12, ranks))
        self.assertEqual(checks.plan_shape(long_sf, 13, ranks), [])
        long_arc = PLAN.replace("Opening Arc:", "Opening Arc: " + "beat " * 1150)
        self.assertTrue(checks.plan_shape(long_arc, 6, ranks))
        self.assertEqual(checks.plan_shape(long_arc, 7, ranks), [])
        self.assertTrue(checks.plan_shape(PLAN, 2, ranks, before={"Installed Skills": "2"}))
        self.assertEqual(checks.plan_shape(PLAN, 2, ranks, before={"Installed Skills": "1"}), [])
        bad_rank = PLAN.replace("Installed Skills: 0 -> 2", "Rank: Gold -> Apex")
        self.assertIn("Ladder rank", "\n".join(checks.plan_shape(bad_rank, 22, ranks, need_numeric_rise=True)))
        good_arc = ("## Premise Anchor & Stakes\nEscalates the Ch 1 glitched Slot in the Cloud Spire.\n"
                    "## Core Cast & Trajectories\nMara, Rook, and Jamie.\n"
                    "## Seeds & Payoffs\nBronze key opens the spire vault in Ch 12.\n"
                    "## 6-Chapter Roadmap\n" + "\n".join(f"Chapter {k}: Escalating beat {k}." for k in range(7, 13)))
        self.assertEqual(checks.hard("arc", good_arc, n=7), [])
        self.assertTrue(checks.hard("arc", "## Premise Anchor & Stakes\nOnly one section.\n", n=7))
        self.assertEqual(checks.planned("- **Rise:** `Rise: Grit: 17 -> 18 | scene 2 | hold` (print `[Grit: 18]`).")[:4], ("Grit", "17", "18", "2"))

    def test_leak_and_person(self):
        for leaked in ("**Title:** Hold Breath", "CHAPTER THREE: HOLD BREATH", "## Chapter Eleven", "Arc Beat",
                       "He checked the Chapter One transfer log on the slate.",
                       "Let's restart and write the complete polished chapter cleanly.", "Let's replace ribs with chest.",
                       "He checked the diving bells—wait, skip bells—diving rigs along the dock.",
                       "Let's check our actual output—still in thinking? I AM in the output block!"):
            self.assertTrue(checks.leak(leaked), leaked)
        p1 = "The cold air rolling up from the stairs felt like an open cellar door in dead winter, carrying a sharp chill."
        p2 = "Next to him, the apprentice choked on his breath and dropped to one knee in the mud, losing his iron sword."
        self.assertTrue(checks.leak(f"{p1}\n\n{p2}\n\n{p1}\n\n{p2}"))
        self.assertEqual(checks.leak('He joked, "That felt like Chapter One of a bad tutorial. Let\'s make sure we lock it."'), [])
        self.assertEqual(checks.person('"I will," he said. *I have to move.*\n[My Rank: 2]\nHe moved.'), [])
        self.assertEqual(checks.person("The ruin was cold. " * 4 + "He took Hold Breath I at Tier I."), [])
        self.assertTrue(checks.person("I will move. I ran fast. My chest hurt."))
        self.assertEqual(checks.length("word " * 2750, 1000), [])
        self.assertTrue(checks.length("word " * 2850, 1000))
        self.assertTrue(checks.length("word " * 550, 1000))

    def test_report_includes_rhythm_and_voice_benchmarks(self):
        page = "[Rank: Bronze]\n\n" + ("Elias thought about the glowing window while wind tore across the catwalk. " * 6)
        rep = checks.report(page, before={"Rank": "Iron"}, ranks=["Iron", "Bronze"])
        for token in ("rhythm (vs Top-15 RR med)", "voice (vs Top-15 RR med)", "rise Rank: Iron -> Bronze"):
            self.assertIn(token, rep)
        # Temporary mid-fight buff ([Reflex: 15]) before permanent planned rise ([Reflex: 14]) still satisfies Rise 12 -> 14.
        self.assertEqual(checks.rise("Burst!\n[Reflex: 15]\nPermanent!\n[Reflex: 14]\n", 4, {"Reflex": "12"}, [], ("Reflex", "12", "14", "2", "act")), [])
        self.assertTrue(checks.rise("Burst!\n[Reflex: 15]\nBack!\n[Reflex: 12]\n", 4, {"Reflex": "12"}, [], ("Reflex", "12", "14", "2", "act")))
        self.assertEqual(checks.fields("[Heat Load: 26/24 (Overheat)]", {"Heat Load": "10/24"}, []), [])
        self.assertEqual(checks.fields("[Strain: 74/65]", {"Strain": "40/65"}, []), [])
        self.assertEqual(checks.fields("[Vessel: 48/40]\n[Warning: Vessel capacity exceeded. Over-Draw applied.]", {"Vessel": "0/40"}, []), [])
        self.assertEqual(checks.fields("[Audit Notice: Vessel ceiling breached. Over-Draw sustained.]\n[Vessel: 49/40]", {"Vessel": "0/40"}, []), [])
        self.assertTrue(checks.fields("[Vitality: 74/65]", {"Vitality": "40/65"}, []))


class CheckVerbTests(unittest.TestCase):
    def run_check(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["check", *map(str, args)])
        return code, out.getvalue()

    def test_check_verb_reports_on_frozen_chapter(self):
        code, out = self.run_check(OPENING / "lite" / "chapter.md")
        self.assertEqual(code, 1)
        self.assertIn("rise: chapter 1 has no System bracket line", out)
        self.assertIn("rhythm (vs Top-15 RR med)", out)
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"LITHARNESS_HOME": home}):
            files.write(Path(home) / "serials" / "t" / "ch00" / "bible.md", BIBLE)
            files.save(Path(home) / "serials" / "t" / "serial.json", {"words": 2400})
            out = self.run_check(OPENING / "lite" / "chapter.md", "--serial", "t")[1]
        self.assertIn("len-band:", out)
