"""The craft diagnostics and tell counter, on synthetic sentences only."""
import unittest

from litharness import tells

NAMED = {
    "antithesis": "Not a real knock. A sharp warning tap against the iron door.",
    "paradox": "He was leaving without leaving, one foot on the step.",
    "the_way": "Marco checked the lock twice, the way he always checked it.",
    "echo": "Marco checked the lock and counted, then checked the hinge and counted.",
    "chained_and": "She fed the cat and locked the door and killed the lights and slept.",
    "long": "He walked " + "very " * 38 + "far.",
}
PLAIN = (
    "Elias leaned over the iron rail and watched the storm clouds pile up beyond the ridge, "
    "wondering if the wind sensors would hold until morning. He thought about calling Jamie "
    "before the squall hit, then decided against it because his brother would only joke about "
    "the weather, promise he was fine, and hang up before Elias could say another word."
)


def families(text):
    return {family for family, hits in tells.locate(text).items() if hits}


class TellsTests(unittest.TestCase):
    def test_each_family_is_located_and_plain_prose_is_not(self):
        self.assertEqual(set(tells.CEILINGS) | {"long"}, set(NAMED))
        for family, sentence in NAMED.items():
            self.assertIn(sentence, tells.locate(sentence)[family], family)
        self.assertIn("paradox", families("Not a knock, a kick."))
        self.assertIn("antithesis", families("The world didn't just burn—it detonated."))
        self.assertIn("antithesis", families("It wasn't merely sound—it was thunder."))
        self.assertEqual(families("He wanted those boots more than he had ever wanted gold."), set())
        self.assertEqual(families("Forty-six Strength, forty-nine Agility, and fifty-nine Willpower stacked fifteen percent over fifteen percent."), set())
        self.assertIn("chained_and", families("He tripped, and rolled, and scrambled up, and ran."))
        self.assertEqual(families("And a flat ten percent discount on both Mana cost and recoil for storm and blade skills?"), set())
        self.assertEqual(families("His reserves jumped—six hundred and twenty Health, five hundred and twenty Mana."), set())
        self.assertEqual(families("The archway of blue-and-gold light carried the scent of pine smoke, cold stone, and rain."), set())
        self.assertEqual(families("He rolled his shoulders and flicked his hand; a spark of lightning and dark red aura vanished."), set())
        self.assertEqual(families("The hound trotted back the way it had come, shaking sand all the way down the ridge."), set())
        self.assertEqual(families(PLAIN), set())
        self.assertEqual(tells.over(PLAIN), [])

    def test_speech_italics_and_system_lines_are_not_the_narrator(self):
        self.assertEqual(families('"Not a trick. A gift," Tam said.'), set())
        self.assertEqual(families("He thought *not a door, a trap* and moved on."), set())
        page = "[Level: 2]\n[Strength: 7]\n\n*The way he always did it.* He pocketed the key.\n\nSYSTEM INITIALIZING NOW."
        self.assertEqual(families(page), set())
        self.assertEqual(tells.narration(page), "He pocketed the key.")

    def test_a_cut_keeps_sentence_boundaries(self):
        self.assertEqual(tells.narration('He said, "Go now." Then he left.'), "He said,\n\nThen he left.")
        self.assertEqual(tells.narration('He shouted "Stop!" and ran.'), "He shouted and ran.")
        self.assertEqual(tells.sentences("One. Two words.\n\nThree here!"), ["One.", "Two words.", "Three here!"])
        self.assertEqual(tells.sentences('He waited. "Run." Mr. Vance froze.'), ['He waited.', '"Run."', 'Mr. Vance froze.'])
        self.assertEqual(tells.sentences('"Well... maybe we should go." He paused... and smiled.'),
                         ['"Well... maybe we should go."', 'He paused... and smiled.'])
        self.assertEqual(tells.sentences('"Hold on..." she muttered. "Wait..." He stopped.'),
                         ['"Hold on..." she muttered.', '"Wait..."', 'He stopped.'])

    def test_shape_and_diagnose_catch_choppy_micro_paragraphs(self):
        choppy = "\n\n".join(["He stopped.", "Cold steel.", "He listened.", "Nothing.", "He moved."])
        s = tells.shape(choppy)
        self.assertEqual(s["short_para_streak"], 5)
        self.assertLess(s["para_median"], 5.0)
        notes = "\n".join(tells.diagnose(choppy))
        self.assertIn("fragmented", notes)
        self.assertIn("streak", notes)
        self.assertIn("clipped", notes)
        self.assertEqual(tells.shape("")["median"], 0.0)

    def test_flowing_litrpg_paragraph_passes_rhythm_diagnostics(self):
        mid = "He checked his harness buckle and squinted toward the storm wall, trying to decide whether the rigging would hold another gust."
        dlg = '"Hold tight," Mara called from the lower step, gripping the iron rail.'
        flowing = "\n\n".join([PLAIN, mid, dlg, mid, PLAIN, dlg])
        self.assertEqual(tells.diagnose(flowing), [])
        semi = "\n\n".join([PLAIN.replace(" and ", "; ", 2)] * 8)
        self.assertIn("semicolons", "\n".join(tells.diagnose(semi)))
        dense = "\n\n".join([(PLAIN + " " + PLAIN)] * 4)
        self.assertIn("too dense", "\n".join(tells.diagnose(dense)))
        merged = '"Wait," he said. "No way," she answered.'
        self.assertEqual(tells.shape(merged)["multi_speaker"], 1)
        self.assertIn("multiple dialogue speakers", "\n".join(tells.diagnose(merged)))
        stiff = "\n\n".join(["He crouched beneath the iron arch beside the rail while waiting without blinking." * 12] * 4)
        diag = "\n".join(tells.diagnose(stiff))
        self.assertIn("beneath", diag)
        self.assertIn("while", diag)
        art = "\n\n".join(["The wolf leaped. A stone cracked. The blade flashed. An arrow flew." * 14] * 6)
        adiag = "\n".join(tells.diagnose(art))
        self.assertIn("The/A/An", adiag)
        self.assertIn("'-ly' adverbs", adiag)
        self.assertIn("questioning", adiag)
        self.assertIn("commas/1k", adiag)
        mono = "\n\n".join(["He ran up to it and got out on top. A man hit a dog in a mud pit." * 12] * 4)
        self.assertIn("monosyllabic", "\n".join(tells.diagnose(mono)))
        props = "\n\n".join(["He hauled sideways along the brass rail, bruising his ribs, thumb, and heel across the shelf seam." * 12] * 4)
        self.assertIn("hardware props", "\n".join(tells.diagnose(props)))
        dashy = "\n\n".join(["He lunged—fast like a wolf—striking hard—like a storm crashing—as if thunder broke." * 12] * 4)
        ddiag = "\n".join(tells.diagnose(dashy))
        self.assertIn("em-dashes", ddiag)
        self.assertIn("similes", ddiag)
        self.assertIn("'was'/'were'/'had'", ddiag)
        hype = "\n\n".join(["A violet crimson obsidian sapphire blade shrieked past his sternum with furious glare." * 12] * 4)
        hdiag = "\n".join(tells.diagnose(hype))
        self.assertIn("dramatic modifiers", hdiag)
        self.assertIn("violet x", hdiag)
        self.assertIn("'but'", hdiag)
        self.assertEqual(tells.shape("Rina's boar's shield")["contr_1k"], 0.0)
        self.assertGreater(tells.shape("She didn't think it's fine, we'll see.")["contr_1k"], 0.0)
        self.assertGreater(tells.shape("Ash fell like copper pennies across moss.")["simile_1k"], 0.0)
        crutch = ("For one sick second he froze. The blow hit so hard his ribs cracked. "
                  "The whole damn room shook. For one stupid heartbeat he stared.")
        self.assertIn("crutches", "\n".join(tells.diagnose(crutch)))
        ing_heavy = "\n\n".join(["He leaped forward, slashing wide, kicking mud, leaving smoke behind. " * 16] * 4)
        self.assertIn("', -ing'", "\n".join(tells.diagnose(ing_heavy)))
        hyph_heavy = "\n\n".join(["The soot-darkened frost-spear cut the ash-choked forge-tents by twenty-four paces. " * 16] * 4)
        self.assertIn("hyphenated compounds", "\n".join(tells.diagnose(hyph_heavy)))
        hyph_mid = "\n\n".join([("He walked past the mossy wall near stone-moss beds and watched the lantern burn down to tallow while cold air drifted under the old arch. " * 4)] * 6)
        self.assertIn("hyphenated compounds", "\n".join(tells.diagnose(hyph_mid)))
        self.assertEqual(tells.shape("Twenty-four self-taught men stood on the pre-dawn hill.")["hyph_1k"], 0.0)
        self.assertEqual(tells.shape("Half-buried five-foot stakes stood dead-center on the high-grade ledge.")["hyph_1k"], 0.0)
        flat = "\n\n".join(["He walked along the stone dock and checked the ropes and iron crates." * 14] * 4)
        self.assertIn("free indirect thought", "\n".join(tells.diagnose(flat, cfg={"trim": True})))
        self.assertGreaterEqual(len(tells.shape("He didn't wait for the bell. It wasn't trying to kill him fast, but auditing him.")["crutches"]), 2)
        self.assertEqual(tells.shape("Twelve-foot multi-core pillars and fist-sized stones sat bare-handed at point-blank range.")["hyph_1k"], 0.0)
        self.assertEqual(tells.shape("Corvin used Core-Channeling and Gale-Stride with Flash-Reflex.")["hyph_1k"], 0.0)
        targets = "\n\n".join(['"Wait. Instead, you are running around the canyon with a dull blade?" the smith grumbled, lifting the hammer and eyeing the crack. *When bad ore starts splitting the crucible, cooling breaks it.* Better yet, he stood tall and smiled. Instead, the rapier *drank* the cold frost spell from the hall. Still, he stood firm and drew his blade. ' * 14] * 4)
        tdiag = "\n".join(tells.diagnose(targets))
        self.assertIn("from this draft:", tdiag)
        self.assertIn("past progressive", tdiag)
        self.assertIn("never expand contractions", tdiag)
        self.assertNotIn("Better yet", tdiag)
        self.assertNotIn("running around the canyon", tdiag)
        self.assertNotIn("the smith grumbled", tdiag)
        self.assertNotIn("splitting the crucible", tdiag)
        no_marker = "\n\n".join(["He tried to parry the stone club and barely kept his footing on the wet floor. " * 14] * 4)
        self.assertIn("tried to parry", "\n".join(tells.diagnose(no_marker)))
        self.assertIn("*drank*", tdiag)
        self.assertIn("at least ~", tdiag)
        jewels = "Cobalt sparks and amber glow left him breathless across the hall. " * 20
        self.assertGreater(tells.shape(jewels)["hype_1k"], 5.5)
        self.assertIn("cobalt", dict(tells.shape(jewels)["hype_top"]))
        sim = "She walked slowly across the stone hall while her silver lantern drifted beside her elbow. He was still sitting on the ledge. " * 5
        self.assertEqual(tells.shape(sim)["but_ex"], [])
        self.assertEqual(tells.locate("They watched from their windows without realizing their city was turning.")["paradox"], [])
        self.assertEqual(tells.locate("On the way he picked up a shard of glass.")["the_way"], [])
        self.assertEqual(tells.locate("The guide swung inward, against the way the current wanted to go.")["the_way"], [])
        steady = "\n\n".join([" ".join(["He checked the courtyard gate carefully while rain tapped across the stone ledges, noting every guard who stepped past the lantern posts."] * 2)] * 8)
        self.assertNotIn("fragmented", "\n".join(tells.diagnose(steady)))
        mild_was = "\n\n".join([("He was calm, and then he ran across the hall, checked the latch, spoke quietly, stepped forward, lifted the staff, turned the dial, watched the door, crossed the courtyard, grabbed a lantern, tested the hinge, counted three guards, tightened his strap, ducked under an arch, listened to the wind, tapped his blade, and waited patiently. " * 4)] * 4)
        self.assertIn("'was'/'were'/'had'", "\n".join(tells.diagnose(mild_was)))
        td = "\n".join(tells.diagnose(art, cfg={"trim": True}))
        self.assertNotIn("Low interiority", td); self.assertNotIn("Low questioning", td); self.assertIn("Thin interiority", td); self.assertIn("The/A/An", td)
        ly_hi = "\n\n".join(["He quickly quietly sharply fiercely suddenly slowly calmly boldly walked carefully away. " * 14] * 4)
        self.assertIn("Overusing '-ly'", "\n".join(tells.diagnose(ly_hi)))
        body = "His jaw tightened as a cold smile thinned and a wild, hungry thrill hit before a flush crept up and his eyes went wide."
        self.assertGreaterEqual(len(tells.shape(body)["crutches"]), 5)
        self.assertIn("crutches", "\n".join(tells.diagnose("His jaw tightened before his eyes went wide.")))
        ornate = "\n\n".join([("He checked the iron gate beside the narrow flooded stairwell while winter wind rattled. " * 3
                               + "He checked the old iron gate near the narrow flooded stairwell while winter wind rattled past every rusted wall bracket tonight. ") * 4] * 4)
        self.assertIn("overly long/ornate", "\n".join(tells.diagnose(ornate)))
        no_short = "\n\n".join([("She walked across the stone courtyard checking every shaded lantern post. " * 3
                                 + "Before the northern wind shifted past the garden wall, she tightened her cloak and watched the harbor lights flicker down the wet cobbles. ") * 3] * 4)
        self.assertIn("2-5w impact beats", "\n".join(tells.diagnose(no_short)))
        melo = "White-hot pain hit as color drained from her face, quiet rushed back, and the hall went strangely quiet. Was that enough? It had to be. Tight odds, weren't they?"
        self.assertGreaterEqual(len(tells.shape(melo)["crutches"]), 6)
        self.assertGreaterEqual(len(tells.shape("Tasting copper, he felt a tight grin pull at his mouth as copper flooded his tongue.")["crutches"]), 3)
        self.assertGreater(tells.shape("He barked and muttered across the slick rusted catwalk winch dais while slag whipped past. " * 20)["prop_1k"], 3.5)
        self.assertGreater(tells.shape("He barked, hissed, rasped, spat, and muttered as his lethal brutal blade whipped fast. " * 20)["hype_1k"], 4.5)
        nummy = "\n\n".join(["He stepped three paces past Arch 14, paid four coppers for six inches of twine, waited ten heartbeats on Viaduct Three, and crossed five yards. " * 12] * 4)
        self.assertIn("non-progression numbers", "\n".join(tells.diagnose(nummy)))
        self.assertEqual(tells.shape("[Level: 5]\n[Tension: 45/45]\nShe stepped back from the north arch with a handful of coin.")["num_1k"], 0.0)
        p1 = 'Cliff-Harrow gleamed. Her bruised side throbbed behind her eyes in double-knotted boots as red text printed. "My bruised side!" she said.\n\n[Red Text: 5]'
        p2 = 'She climbed past Cliff-Harrow in double-knotted boots. A bruised side ached behind her eyes while red text printed across the valley.'
        echoes = dict(tells.cross_echoes("Pain hit her bruised side behind her eyes in double-knotted boots as Cliff-Harrow shook.", [p1, p2]))
        self.assertIn("bruised side", echoes); self.assertIn("behind her eyes", echoes); self.assertIn("double-knotted boots", echoes); self.assertNotIn("cliff-harrow", echoes)
