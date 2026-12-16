"""Tests for arena.py: blinded dossiers, order-swapped scoring, bias calibration, and Bradley-Terry Elo."""
import contextlib, io, os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import arena
from litharness import files


def _seed_serial(home: Path, slug: str, title: str, chapters: int, tag: str) -> None:
    root = home / "serials" / slug
    files.write(root / "ch00/bible.md", f"# {title}\n\n## Blurb\nA {tag} hero climbs a deadly ladder.\n")
    files.save(root / "manifest.json", {"stages": {"ch01/draft": {"draws": [{"agent": f"fake:{tag}:medium"}]}}, "files": {}})
    for ch in range(1, chapters + 1):
        body = "\n\n".join(f"Chapter {ch} beat {k} for the {tag} saga with clear action and stakes." for k in range(1, 7))
        files.write(root / f"ch{ch:02d}/chapter.md", body + "\n")
        files.write(root / f"ch{ch:02d}/sheet.txt", f"[Rank: Iron]\n[Level: {ch}]\n")
        files.write(root / f"ch{ch:02d}/report.md", f"# Ch {ch}\n")


class ArenaTests(unittest.TestCase):
    def test_verdict_parsing_and_chapter_picker(self):
        self.assertEqual(arena.pick_chapters(2), [1, 2])
        self.assertEqual(arena.pick_chapters(12), [1, 6, 12])
        self.assertEqual(arena.pick_chapters(24), [1, 12, 24])
        self.assertEqual(arena.parse_verdict("=== REPORT ===\nGood.\n=== VERDICT ===\nWINNER: BETA\n"), "BETA")
        self.assertIsNone(arena.parse_verdict("=== VERDICT ===\nWINNER: ALPHA\nWINNER: BETA\n"))
        long_ch = "\n\n".join([f"Opening hook paragraph {i} " + "word " * 30 for i in range(12)] + ["Final climax payoff sentence."])
        trimmed = arena._trim_paragraphs(long_ch, 900)
        self.assertIn("Opening hook paragraph 0", trimmed)
        self.assertIn("[... middle excerpted ...]", trimmed)
        self.assertIn("Final climax payoff sentence.", trimmed)

    def test_order_swapped_scoring_and_bradley_terry(self):
        books = ["book-a", "book-b", "book-c__shuffled"]
        rows = [
            # Judge 1 (consistent): A beats B, A beats C, B beats C
            {"a": "book-a", "b": "book-b", "order": "ab", "judge": "j1:m:m", "slot_pick": "ALPHA", "winner": "book-a"},
            {"a": "book-a", "b": "book-b", "order": "ba", "judge": "j1:m:m", "slot_pick": "BETA", "winner": "book-a"},
            {"a": "book-a", "b": "book-c__shuffled", "order": "ab", "judge": "j1:m:m", "slot_pick": "ALPHA", "winner": "book-a"},
            {"a": "book-a", "b": "book-c__shuffled", "order": "ba", "judge": "j1:m:m", "slot_pick": "BETA", "winner": "book-a"},
            {"a": "book-b", "b": "book-c__shuffled", "order": "ab", "judge": "j1:m:m", "slot_pick": "ALPHA", "winner": "book-b"},
            {"a": "book-b", "b": "book-c__shuffled", "order": "ba", "judge": "j1:m:m", "slot_pick": "BETA", "winner": "book-b"},
            # Judge 2 (pure Slot-A bias): picks ALPHA in both orders -> draw + 100% Slot-A bias
            {"a": "book-a", "b": "book-b", "order": "ab", "judge": "j2:m:m", "slot_pick": "ALPHA", "winner": "book-a"},
            {"a": "book-a", "b": "book-b", "order": "ba", "judge": "j2:m:m", "slot_pick": "ALPHA", "winner": "book-b"},
        ]
        scored = arena.score_matches(books, rows)
        self.assertGreater(scored["overall"]["book-a"], scored["overall"]["book-b"])
        self.assertGreater(scored["overall"]["book-b"], scored["overall"]["book-c__shuffled"])
        self.assertEqual(scored["judges"]["j1:m:m"]["consistent"], 3)
        self.assertEqual(scored["judges"]["j1:m:m"]["ctrl_beats"], 2.0)
        self.assertEqual(scored["judges"]["j2:m:m"]["consistent"], 0)
        self.assertEqual(scored["judges"]["j2:m:m"]["alpha_picks"], 2)
        self.assertEqual(scored["wdl"]["book-a"], [2, 1, 0])

    def test_dossier_blinding_control_and_resumable_run(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"LITHARNESS_HOME": tmp}):
            home = Path(tmp)
            _seed_serial(home, "alpha-slug", "Secret Title Alpha", 12, "stormblade")
            _seed_serial(home, "beta-slug", "Secret Title Beta", 6, "ironforge")
            d_intact = arena.dossier("alpha-slug", chapters=[1, 3, 6])
            d_shuf = arena.dossier("alpha-slug__shuffled", chapters=[1, 3, 6])
            self.assertNotIn("Secret Title Alpha", d_intact)
            self.assertNotIn("alpha-slug", d_intact)
            self.assertIn("Chapter 1 of 6", d_intact)
            self.assertIn("Chapter 6 of 6", d_intact)
            self.assertIn("[Level: 6]", d_intact)
            self.assertNotIn("[Level: 12]", d_intact)
            self.assertNotIn("of 12", d_intact)
            self.assertNotEqual(d_intact, d_shuf)
            calls = []

            def fake_call(prompt, cdir, *, system, agent, timeout=600):
                calls.append(cdir.name)
                alpha_part = prompt.split("--- MANUSCRIPT ALPHA ---")[1].split("--- MANUSCRIPT BETA ---")[0]
                pick = "ALPHA" if "stormblade" in alpha_part and "beat 1" in alpha_part.splitlines()[5] else "BETA"
                return f"=== REPORT ===\n5. Decisive Difference: Clear edge.\n=== VERDICT ===\nWINNER: {pick}\n", {
                    "seconds": 0.1, "usage": {"input_tokens": 100, "output_tokens": 50}}

            with mock.patch.object(arena.serial, "pinned", return_value=None), contextlib.redirect_stdout(io.StringIO()):
                board = arena.run_arena("test-cup", ["alpha-slug", "beta-slug"], ["j1:m:m"],
                                        control="alpha-slug", jobs=1, call=fake_call)
                self.assertTrue(board.is_file())
                first_calls = len(calls)
                self.assertEqual(first_calls, 6)  # 3 pairs * 2 orders * 1 judge
                arena.run_arena("test-cup", ["alpha-slug", "beta-slug"], ["j1:m:m"],
                                control="alpha-slug", jobs=1, call=fake_call)
                self.assertEqual(len(calls), first_calls)  # fully cached on resume
            md = files.read(board)
            self.assertIn("Leaderboard", md)
            self.assertIn("Judge Calibration", md)
            d12 = arena.dossier("alpha-slug", chapters=[1, 6, 12])
            self.assertIn("Arc Sheet Milestones", d12)
            self.assertIn("Ch 6: Rank=Iron, Level=6 | Ch 12: Rank=Iron, Level=12", d12)
            files.write(home / "serials/alpha-slug/ch00/bible.md", "# T\n\n## Cast\n- **Mara**: ally.\n- **Rook**: rival.\n")
            files.write(home / "serials/alpha-slug/ch12/chapter.md", "Mara met the hero on the pier.\n")
            self.assertEqual(arena.book_metrics("alpha-slug")["cast"], "1/2")


if __name__ == "__main__":
    unittest.main()
