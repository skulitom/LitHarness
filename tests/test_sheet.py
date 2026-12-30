import unittest

from litharness import sheet

SYSTEM = """A blue pane only he can see.
Ladder: Iron, Bronze -> Silver, Gold
Start:
- [Rank: Iron]
[Slots: 1/1]

[Grip: 3]
People: none here
"""
RANKS = ["Iron", "Bronze", "Silver", "Gold"]


class SheetTests(unittest.TestCase):
    def test_ladder_and_values(self):
        self.assertEqual(sheet.ladder(SYSTEM), RANKS)
        self.assertEqual(sheet.value("12", RANKS), (12, None))
        self.assertEqual(sheet.value("bronze", RANKS), (2, None))
        self.assertEqual(sheet.value("3 / 5", RANKS), (3, 5))
        for raw in ("twelve", "-3", "Copper", "1 of 3"):
            self.assertIsNone(sheet.value(raw, RANKS), raw)
        for raw in ("3, Holdfast, Gill, Joint Lock", "3 — Holdfast", "3 (two active)", "3 - spent"):
            self.assertEqual(sheet.value(raw, RANKS), (3, None), raw)  # serials/slot ch03: a count with its gloss
        self.assertEqual(sheet.value("Bronze (since dawn)", RANKS), (2, None))
        self.assertEqual(sheet.value("16 -> 18", RANKS), (18, None))
        self.assertEqual(sheet.value("Iron → Bronze", RANKS), (2, None))
        self.assertEqual(sheet.value("100/100 -> 120/120", RANKS), (120, 120))
        self.assertEqual(sheet.replay({"Agility": "16"}, "[Agility: 16 -> 18]\n", RANKS)[0]["Agility"], "18")
        self.assertEqual(sheet.replay({"Health": "50/50"}, "[Health: 60/60 (Restored)]\n", RANKS)[0]["Health"], "60/60")
        after_d, ev_d = sheet.replay({"Unspent Points": "0", "Health": "50/50"}, "[Unspent Points: +3]\n[Health: +10]\n", RANKS)
        self.assertEqual(after_d, {"Unspent Points": "3", "Health": "50/50"})
        self.assertEqual([(k, l, o, n) for k, l, o, n, _ in ev_d], [("rise", "Unspent Points", "0", "3")])
        self.assertEqual(sheet.order("0/4", RANKS), 4)

    def test_start_lines_become_the_first_sheet(self):
        self.assertEqual(sheet.start(SYSTEM), {"Rank": "Iron", "Slots": "1/1", "Grip": "3"})
        self.assertEqual(sheet.start("Start: [Rank: Iron] [Slots: 1/1]\nPeople: two"),
                         {"Rank": "Iron", "Slots": "1/1"})
        with_cards = "Start:\n\n[Rank: Iron]\n[Level: 1]\n\nAttributes are Might and Will.\n\n[Skill: Fusion]\n[Cost: 20 Mana]\n"
        self.assertEqual(sheet.start(with_cards), {"Rank": "Iron", "Level": "1"})
        self.assertEqual(sheet.read(sheet.render(sheet.start(SYSTEM))), sheet.start(SYSTEM))

    def test_only_whole_bracket_lines_are_status_lines(self):
        page = "[STATUS] Owen, rank 2\nHe said [Grip: 4] quietly.\n  [Grip: 4]  \n[The System hums]\n"
        self.assertEqual([(label, raw) for label, raw, _ in sheet.fields(page)], [("Grip", "4")])

    def test_replay_keeps_the_last_value_and_names_each_change(self):
        before = sheet.start(SYSTEM)
        page = ("[rank: Bronze]\nHe ran.\n[Slots: 0/2]\n[Grip: 2]\n[Skill: Air Step]\n"
                "[Breath: 3]\n[Slots: 0/2]\n")
        after, events = sheet.replay(before, page, RANKS)
        self.assertEqual(after, {"Rank": "Bronze", "Slots": "0/2", "Grip": "2", "Breath": "3"})
        self.assertEqual([(kind, label) for kind, label, *_ in events],
                         [("rise", "Rank"), ("rise", "Slots"), ("fall", "Grip"), ("new", "Breath")])
        self.assertEqual(events[0][2:4], ("Iron", "Bronze"))

    def test_skill_cards_and_notice_labels_never_corrupt_hero_sheet(self):
        before = {"Rank": "Silver", "Level": "1", "Mana": "20/24"}
        page = (
            "[Skill Seed: Skim]\n[Rank: Iron]\n[Cost: 4]\n\n"
            "[Required rank: Gold]\n[Level Gained: 2]\n[XP Gained: 250]\n[Promotion Available: Gold]\n"
            "[Mana Required: 7]\n[Link Cost: 8]\n[Hunt Berth Awarded: Iron]\n[Claim Line Anchored: 6]\n[Durability: 94/100]\n[Ash-Vein Runeblade Durability: 180/180]\n[Fracture Load Reduced: 24/100]\n[Health Recovery: 39]\n[Cauldron Expansion Complete: 125]\n[Furnace Heat Stabilized: 45/120]\n[Rank Breakthrough: Silver]\n[Notification: Deck Strain 86/100]\n[Alert: Threshold 90/100]\n\n"
            "[Skill Taken: Ballast]\n[Skill Rank: 1]\n[Grade: Mark]\n[Mana Cost: 4]\n"
            "[Level Up: 2]\n[Level: 2]\n[Mana: 16/24]\n\n"
            "[Enemy Sigil Copied: Wake Fang]\n[Mana: 18/24]\n[Skill: Wake Fang]\n[Rank: Iron]\n\n"
            "[Item: Sea Chart]\n[Charted Depth: Gold]\n[Durability: 94/100]\n\n"
            "[Recognized Contest: Heat One]\n[Candidates Remaining: 1]\n[Level: 2]\n\n"
            "[PREY SLAIN: Steppe Drake — Level 6]\n[Experience Gained: +400 XP]\n[Unspent Points: 3]\n\n"
            "[Enemy Slain: Jade Viper]\n[Target Grade: Bronze — Peak]\n[Level Up! Initiate Level 2 -> Level 3]\n[Mind Threshold Reached: 20 — Schematic Unlocked!]\n[LONG-RANGE APEX SIGNATURES LOCKED ONTO YOUR TRAIL: 3]\n\n"
            "[Target Slain: Centipede]\n[Level Up: 3 -> 4]\n[Mana: 22/24]\n\n"
            "[Mana: 16/24 | Fracture Load: 54/100 -> 60/100]\n"
            "[Experience Gained: +300 XP | Level Up! Level 4 -> Level 5]\n\n"
            "[Target Neutralized: Gou Ren]\n[Level Up! Level: 6]\n[Rank Promotion: Bronze -> Silver]\n[Rank Up! Rank: Bronze -> Silver]\n[Attributes Updated: Strength 15, Toughness 20]\n\n"
            "[Title Unlocked: Fate-Thief (+2 Resolve)]\n[Rank: Iron]\n[Resolve: 19]\n\n"
            "[Reward: +1 Arcana]\n[Rank: Iron]\n[Arcana: 21]\n\n"
            "[Core: Plated Rift Boar]\n[Grade: Rare]\n[Mana: 99/99]\n\n"
            "[Ration Pearl: Sealed]\n[Stored Mana: 2]\n\n"
            "[Target: Ash Wyvern]\n[Rank: Gold]\n[Level: 99]\n[Health: 999/999]\n"
        )
        after, events = sheet.replay(before, page, RANKS)
        self.assertEqual(after, {"Rank": "Silver", "Level": "6", "Mana": "16/24", "Unspent Points": "3", "Fracture Load": "60/100", "Strength": "15", "Toughness": "20", "Resolve": "19", "Arcana": "21"})
        self.assertEqual([(kind, label) for kind, label, *_ in events], [("rise", "Level"), ("new", "Unspent Points"), ("rise", "Level"), ("rise", "Level"), ("new", "Fracture Load"), ("rise", "Level"), ("rise", "Level"), ("new", "Strength"), ("new", "Toughness"), ("new", "Resolve"), ("new", "Arcana")])
        # Isolated enemy-appraisal rank flashes jumping >2 Ladder tiers are ignored (even with glosses).
        big_ranks = ["Spark", "Fang", "Horn", "Mantle", "Apex"]
        after2, ev2 = sheet.replay({"Rank": "Spark"}, "[Rank: Apex (Enemy)]\n\n[Rank: Fang]\n", big_ranks)
        self.assertEqual(after2["Rank"], "Fang")
        self.assertEqual([(k, o, n) for k, _, o, n, _ in ev2], [("rise", "Spark", "Fang")])
        self.assertEqual(sheet.start("**Start** (at awakening):\n[Rank: Ash]\n[Level: 1]\n\nNext:\n[Rank: Gold]\n"),
                         {"Rank": "Ash", "Level": "1"})
        fenced = "Start:\n```text\n[Rank: Chalk]\n[Level: 1]\n```\n\n```text\n[Inscription Captured: Heel]\n[Skill Rank: Chalk]\n```\n"
        self.assertEqual(sheet.start(fenced), {"Rank": "Chalk", "Level": "1"})
        bang, ev3 = sheet.replay({"Level": "4", "Fracture Load": "76/100"}, "[Level: 5!]\n[Fracture Load: 76/100 -> 92/100!]\n[Fracture Load Surging: 92/100!]\n", ["Iron", "Bronze"])
        self.assertEqual(bang, {"Level": "5", "Fracture Load": "92/100"})
        self.assertEqual([(k, l, n) for k, l, _, n, _ in ev3], [("rise", "Level", "5")])
        kill_stat, ev4 = sheet.replay({"Rank": "Iron", "Palate": "47"}, "[Target Slain: Serpent]\n[Rank: Gold]\n[Grade: Prime]\n[Cauldron Heat Cap Expanded: 150]\n[COMBAT ELIMINATIONS: 2 — DISABLED]\n[Palate: 50]\n", RANKS)
        self.assertEqual(kill_stat, {"Rank": "Iron", "Palate": "50"})
        self.assertEqual([(k, l, n) for k, l, _, n, _ in ev4], [("rise", "Palate", "50")])
        up_stat, ev5 = sheet.replay({"Sigil Slots": "1/1"}, "[Weapon Upgraded: Rapier]\n[Grade: Rare]\n[Effect: Dual channel.]\n[Sigil Slots: 1/1 -> 2/2]\n", RANKS)
        self.assertEqual(up_stat, {"Sigil Slots": "2/2"})
        self.assertEqual([(k, l, n) for k, l, _, n, _ in ev5], [("rise", "Sigil Slots", "2/2")])
        mob, ev6 = sheet.replay({"Level": "1"}, "[Glassback Salamander]\n[Level: 5]\n[Target Grade: Uncommon]\n[Spore Alpha]\n[Level: 6]\n[Estimated Threat Grade: Gold]\n", RANKS)
        self.assertEqual((mob, ev6), ({"Level": "1"}, []))
        pool_sh, ev7 = sheet.replay({"Health": "84/140", "Mana": "420/420", "Neural Sync": "14"}, "[Health: 140 -> 160]\n[Health: 120]\n[Current Mana: 365/420]\n[Max Mana: 470]\n[Neural Sync: 17 (+3)]\n", RANKS)
        self.assertEqual(pool_sh, {"Health": "120/160", "Mana": "470/470", "Neural Sync": "17"})
        self.assertEqual([(k, o, n) for k, _, o, n, _ in ev7], [("rise", "84/140", "160/160"), ("rise", "365/420", "470/470"), ("rise", "14", "17")])
        # Legacy notice lines in sheet.txt never wipe hero stats; XP+Level Up banners and Rank Ascension parse cleanly.
        self.assertEqual(sheet.read("[Rank: Iron]\n[Level: 4]\n[Estimated Threat Grade: Gold]\n[Might: 14]\n"),
                         {"Rank": "Iron", "Level": "4", "Might": "14"})
        asc, ev8 = sheet.replay({"Rank": "Iron", "Level": "4"}, "[Experience Gained: +1,800 XP — Level Up! (Level 4 -> Level 5)]\n[Rank Breakthrough Triggered: Six-Element Catalytic Siphon Complete!]\n[RANK ASCENSION: Iron -> Bronze!]\n[Skill Level Up: Spark (Level 1 -> Level 2)]\n", RANKS)
        self.assertEqual(asc, {"Rank": "Bronze", "Level": "5"})
        self.assertEqual([(k, l, n) for k, l, _, n, _ in ev8], [("rise", "Level", "5"), ("rise", "Rank", "Bronze")])
        cons, ev9 = sheet.replay({"Willpower": "17", "Agility": "56", "Arcana": "8"}, "[Item Consumed: Anchor Catalyst]\n[Mana Absorbed: 40]\n[Mana Regenerated: 340/340]\n[Spire Resonance Locked: 1/7]\n[Willpower: 19]\n\n[Equipment Bound: Manticore Wrap]\n[Agility: 58]\n\n[Item: Bog-Steel Saber]\n[Trait: Channeled Fuller]\n[Item Updated: Whetstone — 2/3 Charges Remaining]\n[Arcana: 9]\n", RANKS)
        self.assertEqual((cons, [(k, l, n) for k, l, _, n, _ in ev9]), ({"Willpower": "19", "Agility": "58", "Arcana": "9"}, [("rise", "Willpower", "19"), ("rise", "Agility", "58"), ("rise", "Arcana", "9")]))
        promo, ev10 = sheet.replay({"Rank": "Iron", "Level": "3"}, "[BOSS STAGE CLEARED — PROMOTION GRANTED]\n[Rank: Iron -> Bronze]\n[Level: 4]\n[1. Owen — Rank: Bronze | Level: 4]\n[2. Rival — Rank: Iron | Level: 3]\n[Recommended Level: 6–8]\n[STAGE LOCKDOWN IN 00:05]\n[Trophy: Feeding Palate]\n[Grade: Iron]\n[Uses: 1]\n", RANKS)
        self.assertEqual((promo, [(k, l, n) for k, l, _, n, _ in ev10]), ({"Rank": "Bronze", "Level": "4"}, [("rise", "Rank", "Bronze"), ("rise", "Level", "4")]))
        trial, ev11 = sheet.replay({"Rank": "Iron", "Pulse": "9/30"}, "[Wrong Knit: Hush Plates]\n[Pulse Cost Under Load: 14]\n\n[Scored bout: Tide-Measure]\n[Output cap: Bronze]\n[Exchanges: 3]\n\n[Rank Trial: White Congregation]\n[Contestants: 1]\n[Rank Award on Completion: Bronze]\n\n[Rank Trial Complete: White Congregation]\n[Bodies Surviving: 100/100]\n[Rank: Bronze]\n[Foreign Form Slots Occupied: 0/1]\n\nNext.\n\n[Rank Trial: Passed]\n[Trial Condition: Defeat opponent]\n[Catalyst Retained]\n[Rank: Silver]\n[Anchor Load: 1/2]\n[Heart Compatibility: Silver]\n[Bloodline Slot Opened: Silver]\n[Casualty Reports Attached: 1]\n[Distinct Breeder Records: 2]\n[Resident Population: 61,402]\n[Hunt XP Earned: 1]\n[Hunt XP Spent: 1]\n[Living Subjects in Household: 23]\n[Opening Bid: 300]\n[Charter Reserve Increase: 8]\n[Kills Credited: 0]\n[Bells Elapsed: 2/3]\n[Erased Memories in Custody: 0]\n[Destiny slots full: 2/2]\n[Rank Threshold Broken: Bronze]\n[Attribute Allocated: Agility 9 -> 10]\n\n[Gold Rank Trial Cleared]\n[Rank: Gold]\n", RANKS)
        self.assertEqual((trial, [(k, l, n) for k, l, _, n, _ in ev11]), ({"Rank": "Gold", "Pulse": "9/30", "Foreign Form Slots Occupied": "0/1", "Anchor Load": "1/2", "Agility": "10"}, [("rise", "Rank", "Bronze"), ("new", "Foreign Form Slots Occupied", "0/1"), ("rise", "Rank", "Silver"), ("new", "Anchor Load", "1/2"), ("new", "Agility", "10"), ("rise", "Rank", "Gold")]))
        self.assertEqual(sheet.replay({"Rank": "Hide Grade"}, "[Breakthrough Achieved: Fang Grade]\n[Rank: Fang Grade]", ["Hide Grade", "Fang Grade"])[0], {"Rank": "Fang Grade"})
        prey_c, ev12 = sheet.replay({"Rank": "Iron", "Vitality": "15/65"}, "[PREY CONSUMED: Rift Drake]\n[Biomass Expended: 25]\n[Rank: Bronze]\n[Vitality: 11/85]\n", RANKS)
        self.assertEqual((prey_c, [(k, l, n) for k, l, _, n, _ in ev12]), ({"Rank": "Bronze", "Vitality": "11/85"}, [("rise", "Rank", "Bronze"), ("rise", "Vitality", "11/85")]))
        self.assertEqual(sheet.replay({"Rank": "Iron"}, "[Target Eliminated: Boss]\n[Rank Breakthrough]\n[Rank: Bronze]\n", RANKS)[0], {"Rank": "Bronze"})
        self.assertEqual(sheet.replay({"Rank": "Iron", "Strain": "10/40"}, "[Loupe Strain: 28/25]\n[Strain: 20/40]\n", RANKS)[0], {"Rank": "Iron", "Strain": "20/40"})
        self.assertEqual(sheet.replay({"Rank": "Provisional"}, "[Origin World: 419 — Foreclosed (Debt Transfer Active)]\n[Audit Docket: 7 — Open]\n", ["Provisional"])[0], {"Rank": "Provisional"})
        salvage = "[Target: Belfry Crab]\n[Target Grade: Rare]\n[Effect: +24 Hull Mass, -44 Hunger Debt]\n[Hull Mass: 84/120]\n[Hunger Debt: 0/80]\n"
        self.assertEqual(sheet.replay({"Hull Mass": "60/120", "Hunger Debt": "44/80"}, salvage, RANKS)[0], {"Hull Mass": "84/120", "Hunger Debt": "0/80"})
        sk_exit = "[Skill Unlocked: Over-Conjugate]\n[Skill Rank: Draft]\n[Breath: 0/30]\n[Clarity: 11]\n"
        self.assertEqual(sheet.replay({"Rank": "Draft", "Breath": "9/30", "Clarity": "10"}, sk_exit, ["Draft", "Clause"])[0], {"Rank": "Draft", "Breath": "0/30", "Clarity": "11"})
        self.assertEqual(sheet.replay({"Audacity": "10"}, "[Item Destroyed: Glass Piton]\n[Audacity: 11]\n", RANKS)[0], {"Audacity": "11"})
        self.assertEqual(sheet.replay({"Predator Cold": "56/100"}, "[Predator Cold permanently reduced: 56/100 -> 48/100]\n[Threat Reduced: Low]\n", RANKS)[0], {"Predator Cold": "48/100"})
        self.assertEqual(sheet.replay({"Self Boundary": "64/100"}, "[Second Boundary: 0/100]\n[Ally Health: 12/40]\n[Self Boundary: 48/100]\n", RANKS)[0], {"Self Boundary": "48/100"})
        self.assertEqual(sheet.replay({"Claim": "6"}, "[Claim: 419 — Foreclosed]\n[Claim: 7]\n", RANKS)[0], {"Claim": "7"})
        self.assertEqual(sheet.replay({"Poise": "12"}, "[Poise Leverage: 12]\n[Poise Leverage Applied: 12]\n[Charge Drained: 16]\n[Poise: 13]\n", RANKS)[0], {"Poise": "13"})
        self.assertEqual(sheet.start("Start:\n[Rank: Husk]\n[Boss Vigor: 40/40]\n[Might: 11]\n"), {"Rank": "Husk", "Boss Vigor": "40/40", "Might": "11"})
        self.assertEqual(sheet.replay({"Boss Vigor": "40/40", "Might": "11"}, "[Boss: Iron Stag]\n[Might: 99]\n\nNext.\n\n[Boss Vigor: 28/40]\n[Might: 12]\n", RANKS)[0], {"Boss Vigor": "28/40", "Might": "12"})
        self.assertEqual(sheet.replay({"Rank": "Scullion"}, "[Skill Acquired: Gloom Exhale]\n[Skill Rank: Basic]\n[Rank: Butcher]\n", ["Scullion", "Butcher"])[0], {"Rank": "Butcher"})
        self.assertEqual(sheet.replay({"Focus": "13"}, "[CATALYST AUDIT: DEAD BRANCH MARROW]\n[Focus: 14]\n", RANKS)[0], {"Focus": "14"})
        self.assertEqual(sheet.replay({"Focus": "17"}, "[Eligible Claimants: 3]\n[Focus: 18]\n", RANKS)[0], {"Focus": "18"})
        self.assertEqual(sheet.replay({"Resonance": "7"}, "[Item Assessed: Oathbound Vambrace | Grade: Knighted]\n[Resonance: 8]\n", RANKS)[0], {"Resonance": "8"})
        self.assertEqual(sheet.replay({"Rank": "Folded", "Edge Charge": "2/70"}, "[Trial Bargain Cleared: Live-Load]\n[Rank: Tempered]\n[Edge Charge: 46/110]\n[Voluntary Cold Iron Burn: 16]\n", ["Folded", "Tempered"])[0], {"Rank": "Tempered", "Edge Charge": "46/110"})
        self.assertEqual(sheet.replay({"Edge Charge": "0/220"}, "[Edge Charge Siphoned: 54]\n[Edge Charge: 54/220]\n", RANKS)[0], {"Edge Charge": "54/220"})
        self.assertEqual(sheet.replay({"Rank": "Flicker", "Lumen Tether": "0/40"}, "[Item Acquired: Heliostat Core Lens]\n[Grade: Superior]\n[Rank: Penumbra]\n[Lumen Tether: 0/65]\n[Tether Expenditure: 16]\n[Thermal Occlusion Penalty: 2]\n", ["Flicker", "Penumbra"])[0], {"Rank": "Penumbra", "Lumen Tether": "0/65"})
        self.assertEqual(sheet.replay({"Rank": "Atlas"}, "[Scale: Atlas (Three Basin Convergence)]\n[Rank: Worldline]\n", ["Atlas", "Worldline"])[0], {"Rank": "Worldline"})
        self.assertEqual(sheet.replay({"Rank": "Nuisance"}, "[Rank: Provoker (Nuisance -> Provoker)]\n", ["Nuisance", "Provoker"])[0], {"Rank": "Provoker"})
        self.assertEqual(sheet.replay({"Threat Pool": "105/1500"}, "[Audit Clamp Surcharge: 0]\n[Threat Pool: 105/1500]\n", RANKS)[0], {"Threat Pool": "105/1500"})
        self.assertEqual(sheet.replay({"Drop Weight": "120/120", "Black Feather": "50/100"}, "[Skill Activated: Force Drop | Skill Rank: Trinket]\n[Target Liquidated: Brokerage Vault Lock | Grade: Curio]\n[Drop Weight: 75/120]\n[Black Feather: 44/100]\n", RANKS)[0], {"Drop Weight": "75/120", "Black Feather": "44/100"})
        self.assertEqual(sheet.replay({"Drop Weight": "525/2000", "Gizzard": "11"}, "[Target Overridden: Vault Titan Harvest Table | Grade: Mythic]\n[Drop Weight: 0/2,000]\n[Gizzard: 12]\n", RANKS)[0], {"Drop Weight": "0/2000", "Gizzard": "12"})
        self.assertEqual(sheet.replay({"Writ Ink": "25/40", "Bite": "9"}, "[Target: Ser Halvard | Target Grade: Task]\n[Cost Applied: -20 Writ Ink | -5 Warm Fur]\n[Writ Ink: 5/40]\n[Bite: 9 -> 10]\n", RANKS)[0], {"Writ Ink": "5/40", "Bite": "10"})
        self.assertEqual(sheet.replay({"Writ Ink": "260/1080", "Spite": "15"}, "[Trial Bargain Executed: First Edict Threshold]\n[Cost Applied: -120 Writ Ink]\n[Writ Ink: 140/1080]\n[Writ Ink Cap Scaled: 1080]\n[Spite: 15 -> 16]\n", RANKS)[0], {"Writ Ink": "140/1080", "Spite": "16"})
        self.assertEqual(sheet.replay({"Rank": "Satchel", "Slot Load": "26/100"}, "[Target Grade: Bastion Bailiff]\n[Notice: Hostile tonnage neutralized via rigging leverage.]\n[Rank: Crate]\n[Slot Load: 180/250]\n", ["Pocket", "Satchel", "Crate"])[0], {"Rank": "Crate", "Slot Load": "180/250"})
        self.assertEqual(sheet.replay({"Rank": "Alpha", "Baseline": "64/100"}, "[Skill Rank: Alpha | Cost: 12 Patch Pool | Baseline Drain: 4]\n[Assigned Inspector: Auditor I. Brandt | Clearance: Candidate]\n[Rank: Beta]\n", ["Alpha", "Beta", "Candidate"])[0], {"Rank": "Beta", "Baseline": "64/100"})
        self.assertEqual(sheet.replay({"Patch Pool": "33/100", "Baseline": "16/100", "Focus": "17"}, "[Target: Checkpoint 04]\n[Warning: Zero Pool Overdraw — Baseline Drain Increased]\n[Recovery Value: 0]\n[Patch Pool: 0/100]\n[Baseline: 9/100]\n[Focus: 18]\n", RANKS)[0], {"Patch Pool": "0/100", "Baseline": "9/100", "Focus": "18"})
        self.assertEqual(sheet.replay({"Baseline": "2/100"}, "[Irreversible Fee: Remaining Baseline (2/100 -> 0/100)]\n[Baseline: 0/100]\n", RANKS)[0], {"Baseline": "0/100"})
        self.assertEqual(sheet.replay({"Sap Pool": "50/120", "Living Pulse": "50/100"}, "[Target: Sap Leech — Siphon]\n[Target Grade: Crown]\n[Sap Pool: 30/120]\n[Living Pulse: 20/100]\n", RANKS)[0], {"Sap Pool": "30/120", "Living Pulse": "20/100"})
        self.assertEqual(sheet.replay({"Rank": "Flywheel"}, "[ADVANCEMENT LOGGED: Governor]\n[Rank: Governor]\n", ["Flywheel", "Governor"])[0], {"Rank": "Governor"})
        self.assertEqual(sheet.replay({"Rank": "Temper"}, "[Skill Rank (Hostile Respec): Keystone]\n[Rank: Keystone]\n", ["Temper", "Keystone"])[0], {"Rank": "Keystone"})
        self.assertEqual(sheet.replay({"Rank": "Baste", "Thread Pool": "2/30"}, "[Seam-Tag Ledger // Threshold Cleared]\n[Rank: Stitch]\n[Thread Pool: 2/55]\n", ["Baste", "Stitch"])[0], {"Rank": "Stitch", "Thread Pool": "2/55"})
        self.assertEqual(sheet.replay({"Rank": "Planed", "Draw": "9"}, "[Target Load: Joined]\n[Draw: 10]\n", ["Planed", "Joined"])[0], {"Rank": "Planed", "Draw": "10"})
        self.assertEqual(sheet.replay({"Own Name": "100/100", "Favor Pool": "8/30"}, "[Tether aborted. Favor lost: 4]\n[Debt Collector | Own Name: 58/100]\n[Favor Pool: 12/30]\n", RANKS)[0], {"Own Name": "100/100", "Favor Pool": "12/30"})
        self.assertEqual(sheet.replay({"Rank": "Tap"}, "[RANK ADVANCE: FUSE]\n[Rank: Fuse]\n", ["Tap", "Fuse"])[0], {"Rank": "Fuse"})
        self.assertEqual(sheet.replay({"Rank": "Bearing"}, "[Rank Advanced: Section]\n[Rank: Section]\n", ["Bearing", "Section"])[0], {"Rank": "Section"})
        self.assertEqual(sheet.replay({"Rank": "Note", "Grit": "8"}, "[Ward Grade: Measure]\n[Grit: 9]\n", ["Note", "Measure"])[0], {"Rank": "Note", "Grit": "9"})
        self.assertEqual(sheet.replay({"Nerve": "12"}, "[Target: Intake Pin]\n\n[STAT ADVANCEMENT]\n[Nerve: 13]\n", RANKS)[0], {"Nerve": "13"})
        self.assertEqual(sheet.replay({"Own Heat": "20/100"}, "[Forced Siphon Bleed: 8/100]\n[Own Heat: 8/100]\n", RANKS)[0], {"Own Heat": "8/100"})
        self.assertEqual(sheet.replay({"Rank": "Silver"}, "[Rank: Gold — Vessel Capacity Preserved]\n", RANKS)[0], {"Rank": "Gold"})
        self.assertEqual(sheet.replay({"Leverage": "12"}, "[Bid Leverage: 4]\n[Leverage: 13]\n", RANKS)[0], {"Leverage": "13"})
        self.assertEqual(sheet.replay({"Rank": "Bronze"}, "[Authority: Gold]\n[Rank: Silver]\n", RANKS)[0], {"Rank": "Silver"})
        self.assertEqual(sheet.replay({"Ante Pool": "50/50"}, "[Ante Tithe Deducted: 10]\n[Ante Pool: 40/50]\n", RANKS)[0], {"Ante Pool": "40/50"})
        self.assertEqual(sheet.replay({"Tally Pool": "45/45", "Own Count": "100/100"}, "[Dive Charges: 0/2]\n[Carapace Stacks: 1/4]\n[Charge Momentum: 2/3]\n[Fury: 6/4]\n[Carapace: 4/3]\n[Own Count threshold crossed: 60/100]\n[Tally Pool: 38/65]\n[Own Count: 60/100]\n", RANKS)[0], {"Tally Pool": "38/65", "Own Count": "60/100"})
        self.assertEqual(sheet.replay({"Tally Pool": "65/65"}, "[Clamp: 2/1]\n[Transit Ward: 1/1]\n[Wax Seal: 2/2]\n[Load Tension: 2/3]\n[Brace: 2/2]\n[Docket Tithe paid: 12]\n[Echo Bleed suffered: 6]\n[Milling Pressure: 6/6]\n[Ballast Load: 1/3]\n[Tally Pool: 16/90]\n", RANKS)[0], {"Tally Pool": "16/90"})
