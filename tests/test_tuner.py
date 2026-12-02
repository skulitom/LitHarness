"""Tests for tuner.py: contextual REINFORCE policy updates, separate backend learning, and tuning.json hook."""
import contextlib, io, os
from pathlib import Path
import random
import tempfile
import unittest

from litharness import files, serial, tells
import tuner


class TunerTests(unittest.TestCase):
    def test_contextual_reinforce_learns_separate_backend_optima(self):
        pol = tuner.init_policy(allow_hybrid=True, lr=0.45, seed=7)
        rng = random.Random(7)
        x_agy, k_agy = tuner.context("agy:gemini-4-neon:medium")
        x_codex, k_codex = tuner.context("codex:gpt-6.2-sol:medium")
        for _ in range(45):
            a1 = tuner.sample_action(pol, x_agy, rng=rng)
            r1 = (1.0 if a1["disc"]["scenes"] == "2-strict" else 0.0) + (1.0 if a1["cont"]["target_words"] < 2000 else 0.0)
            tuner.update_policy(pol, x_agy, k_agy, a1, r1 / 2.0)
            a2 = tuner.sample_action(pol, x_codex, rng=rng)
            r2 = (1.0 if a2["disc"]["scenes"] == "2-flex" else 0.0) + (1.0 if a2["cont"]["target_words"] > 2350 else 0.0)
            tuner.update_policy(pol, x_codex, k_codex, a2, r2 / 2.0)
        best_agy = tuner.sample_action(pol, x_agy, greedy=True)
        best_codex = tuner.sample_action(pol, x_codex, greedy=True)
        self.assertEqual(best_agy["disc"]["scenes"], "2-strict")
        self.assertEqual(best_codex["disc"]["scenes"], "2-flex")
        self.assertLess(best_agy["cont"]["target_words"], best_codex["cont"]["target_words"])
        self.assertLess(pol["cont"]["target_words"]["sigma"], 260.0)

    def test_to_tuning_and_tells_cfg_hook(self):
        pol = tuner.init_policy(allow_hybrid=True)
        x, _ = tuner.context("agy:gemini-4-neon:medium")
        act = tuner.sample_action(pol, x, greedy=True)
        act["disc"]["effort_mode"] = "codex-draft-agy-polish"
        tw, tuning = tuner.to_tuning(act, "agy:gemini-4-neon:medium")
        self.assertIn(tw, range(1300, 2900, 100))
        self.assertEqual(tuning["stage_agents"]["draft"], "codex:gpt-6.2-sol:medium")
        self.assertEqual(tuning["stage_agents"]["polish"], "agy:gemini-4-neon:medium")
        # tells.diagnose respects cfg overrides
        text = " ".join(["He walked fast across the dark stone hall and drew his sword."] * 60)
        self.assertIn("commas/1k", "\n".join(tells.diagnose(text, cfg={"comma_floor": 60.0})))
        self.assertNotIn("commas/1k", "\n".join(tells.diagnose(text, cfg={"comma_floor": 0.0})))

    def test_composite_reward_and_summary(self):
        r_clean = tuner.composite_reward(0.8, {"retry_rate": 0.0, "tells_rate": 0.0, "bloat_rate": 0.0})
        r_hack = tuner.composite_reward(0.8, {"retry_rate": 0.5, "tells_rate": 0.5, "bloat_rate": 1.0})
        self.assertGreater(r_clean, r_hack)
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict(os.environ, {"LITHARNESS_HOME": tmp}):
            root = tuner.tuner_root("demo")
            pol = tuner.init_policy(allow_hybrid=True)
            files.save(root / "policy.json", pol)
            x, _ = tuner.context("codex:gpt-6.2-sol:medium")
            act = tuner.sample_action(pol, x, greedy=True)
            act["disc"]["effort_mode"] = "med-plan-high-draft"
            tuner.append_episode(root / "episodes.jsonl", {
                "ep": 1, "slug": "e1", "agent": "codex:gpt-6.2-sol:medium", "ctx": "codex", "brief": "b.txt",
                "anchors": ["a"], "action": act, "target_words": 2600, "win_rate": 0.9,
                "penalties": {"avg_words": 2550}, "reward": 0.85})
            replayed = tuner.replay_policy("demo")
            self.assertEqual(replayed["step"], 1)
            self.assertEqual(tuner.sample_action(replayed, x, greedy=True)["disc"]["effort_mode"], "med-plan-high-draft")
            md = files.read(tuner.write_summary("demo"))
            self.assertIn("LitHarness Hierarchical RL Tuner: demo", md)
            self.assertIn("Greedy Learned Policy Per Backend", md)

    def test_hierarchical_beat_rl_and_cup_promotion(self):
        pol = tuner.init_policy(allow_hybrid=True, lr=0.45, seed=11)
        rng = random.Random(11)
        bx_open, ko = tuner.beat_context("agy:gemini-4-neon:medium", "opening", True)
        bx_mid, km = tuner.beat_context("agy:gemini-4-neon:medium", "middle", True)
        for _ in range(30):
            ao = tuner.sample_action(pol["beat"], bx_open, rng=rng, specs=tuner.BEAT_SPECS)
            tuner.update_policy(pol["beat"], bx_open, ko, ao, 1.0 if ao["disc"]["polish_effort"] == "high" else 0.0, specs=tuner.BEAT_SPECS)
            am = tuner.sample_action(pol["beat"], bx_mid, rng=rng, specs=tuner.BEAT_SPECS)
            tuner.update_policy(pol["beat"], bx_mid, km, am, 1.0 if am["disc"]["polish_effort"] == "medium" else 0.0, specs=tuner.BEAT_SPECS)
        _, tuning = tuner.to_tuning(tuner.sample_action(pol, tuner.context("agy:gemini-4-neon:medium")[0], greedy=True), "agy:gemini-4-neon:medium", policy=pol)
        self.assertEqual(tuning["beats"]["opening"]["stage_agents"]["polish"], "agy:gemini-4-neon:high")
        self.assertEqual(tuning["beats"]["middle"]["stage_agents"]["polish"], "agy:gemini-4-neon:medium")
        hyb = tuner.sample_action(pol, tuner.context("agy:gemini-4-neon:medium")[0], greedy=True)
        hyb["disc"]["effort_mode"] = "agy-plan-codex-draft"
        _, htuning = tuner.to_tuning(hyb, "agy:gemini-4-neon:medium", policy=pol)
        self.assertTrue(htuning["beats"]["opening"]["stage_agents"]["polish"].startswith("codex:"))
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict(os.environ, {"LITHARNESS_HOME": tmp}):
            root = tuner.tuner_root("hier")
            files.save(root / "policy.json", tuner.init_policy(allow_hybrid=True))
            x, _ = tuner.context("codex:gpt-6.2-sol:medium")
            act = tuner.sample_action(tuner.init_policy(allow_hybrid=True), x, greedy=True)
            tuner.append_episode(root / "episodes.jsonl", {
                "ep": 1, "slug": "tune-hier-e01", "agent": "codex:gpt-6.2-sol:medium", "ctx": "codex", "brief": "b.txt",
                "anchors": ["a"], "action": act, "target_words": 2400, "win_rate": 0.8,
                "penalties": {"avg_words": 2400, "retry_rate": 0.0, "tells_rate": 0.0, "bloat_rate": 0.0}, "reward": 0.8})
            cup_dir = Path(tmp) / "evals" / "arena" / "cup-test"
            tuner.append_episode(cup_dir / "matches.jsonl", {"a": "tune-hier-e01", "b": "champ", "order": "ab", "judge": "codex:gpt-6.2-sol:medium", "slot_pick": "ALPHA", "winner": "tune-hier-e01"})
            tuner.append_episode(cup_dir / "matches.jsonl", {"a": "tune-hier-e01", "b": "champ", "order": "ba", "judge": "codex:gpt-6.2-sol:medium", "slot_pick": "BETA", "winner": "tune-hier-e01"})
            added = tuner.promote_cup("hier", "cup-test")
            self.assertEqual((len(added), added[0]["cup_win"], tuner.promote_cup("hier", "cup-test")), (1, 1.0, []))
            self.assertEqual(tuner.replay_policy("hier")["step"], 2)
            # End-to-end mocked Tier-1 run_polish_step (zero external CLI calls)
            sb = serial.folder("demo-bk")
            files.save(sb / "serial.json", {"words": 200})
            files.write(sb / "ch00" / "bible.md", "# Demo\n## System & Mechanics\nLadder: Iron, Bronze, Silver, Gold\n")
            files.write(sb / "ch00" / "sheet.txt", "[Rank: Iron]\n[Level: 1]\n")
            files.write(sb / "ch01" / "state.md", "## Where\nHero\n")
            files.write(sb / "ch01" / "plan.md", "Title: Rise\n## Progression\nRise: Level: 1 -> 2 | scene 1 | fight\n")
            ch_txt = " ".join(["He swung the iron spear across the wet stone floor and breathed hard."] * 14) + "\n\n[Level: 2]\n"
            files.write(sb / "ch01" / "draft.md", ch_txt); files.write(sb / "ch01" / "chapter.md", ch_txt)
            def fake_call(prompt, directory, **kw):
                out = (ch_txt if "CHAPTER DRAFT TO POLISH" in prompt else
                       "ALPHA: crisp.\nBETA: flat.\nDECISIVE: Alpha wins.\nWINNER: ALPHA\n")
                files.write(directory / "final.md", out)
                return out, {"status": "completed", "seconds": 0.1, "usage": {"input_tokens": 10, "output_tokens": 10}}
            with unittest.mock.patch.object(serial, "pinned"), contextlib.redirect_stdout(io.StringIO()):
                brow = tuner.run_polish_step("hier", "demo-bk", 1, "codex:gpt-6.2-sol:medium",
                                             judges=["codex:gpt-6.2-sol:medium"], call=fake_call)
            self.assertEqual((brow["beat"], brow["fails"], brow["win_rate"]), ("opening", [], 0.5))
            self.assertEqual(tuner.replay_policy("hier")["beat"]["step"], 1)


if __name__ == "__main__":
    unittest.main()
