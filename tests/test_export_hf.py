"""Tests for the stdlib Hugging Face dataset exporter and third-party leak guard."""
import json
from pathlib import Path
import tempfile
import unittest

import export_hf


class ExportHfTests(unittest.TestCase):
    def _seed(self, home: Path) -> None:
        sdir = home / "serials" / "demo-v1"
        (sdir / "ch00").mkdir(parents=True)
        (sdir / "ch01").mkdir(parents=True)
        (sdir / "brief.md").write_text("A synthetic test brief.", encoding="utf-8")
        (sdir / "serial.json").write_text(json.dumps({"words": 1800, "repo": "abcdef1234567890"}), encoding="utf-8")
        (sdir / "ch00" / "bible.md").write_text("# Demo Serial\n## Blurb\nSynthetic story.", encoding="utf-8")
        (sdir / "ch01" / "chapter.md").write_text(
            "Tomas checked the iron lantern and wondered if the storm wall would hold.\n\n[Level: 2]\n",
            encoding="utf-8",
        )
        (sdir / "ch01" / "sheet.txt").write_text("[Level: 2]\n[Health: 20/20]\n", encoding="utf-8")
        (sdir / "ch01" / "report.md").write_text("# First Storm\n", encoding="utf-8")
        cdir = home / "evals" / "arena" / "cup-01"
        cdir.mkdir(parents=True)
        (cdir / "meta.json").write_text(json.dumps({"name": "cup-01", "chapters": 6}), encoding="utf-8")
        (cdir / "leaderboard.json").write_text(json.dumps({
            "name": "cup-01", "books": ["demo-v1", "other"], "judges": ["agy"],
            "scored": {"overall": {"demo-v1": 1600.0}, "by_judge": {}}, "metrics": {"consistency": 1.0},
        }), encoding="utf-8")
        (cdir / "matches.jsonl").write_text(json.dumps({
            "judge": "agy", "a": "demo-v1", "b": "other", "order": "ab", "slot_pick": "ALPHA",
            "winner": "demo-v1", "decisive": "Cleaner voice.", "call": r"C:\Users\secret\file.txt",
        }) + "\n", encoding="utf-8")
        rdir = home / "evals" / "tuner" / "rl-v1"
        rdir.mkdir(parents=True)
        (rdir / "policy.json").write_text(json.dumps({"version": 1}), encoding="utf-8")
        (rdir / "summary.md").write_text("# Summary\n", encoding="utf-8")
        (rdir / "episodes.jsonl").write_text(json.dumps({"slug": "demo-v1", "agent": "agy", "reward": 0.7}) + "\n", encoding="utf-8")

    def test_bundle_sanitizes_paths_and_blocks_third_party_leaks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home, out, ex = root / "home", root / "out", root / "ex"
            self._seed(home)
            m = export_hf.build_bundle(home, out, min_chapters=1, exemplars=ex)
            self.assertEqual((m["novels"], m["chapters"], m["arena_cups"], m["arena_matches"]), (1, 1, 1, 1))
            self.assertEqual(m["rl"]["arc"], 1)
            matches_txt = (out / "data" / "arena_matches.jsonl").read_text(encoding="utf-8")
            self.assertNotIn("secret", matches_txt)
            self.assertIn("config_name: novels", (out / "README.md").read_text(encoding="utf-8"))
            # Inject a 12-word third-party overlap and confirm the leak guard rejects the bundle.
            shelf = home / "shelf"
            shelf.mkdir()
            (shelf / "third.txt").write_text(
                "Tomas checked the iron lantern and wondered if the storm wall would hold.", encoding="utf-8"
            )
            with self.assertRaises(RuntimeError):
                export_hf.build_bundle(home, root / "out2", min_chapters=1, exemplars=ex)
