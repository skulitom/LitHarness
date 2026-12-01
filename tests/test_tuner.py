"""Tests for tuner.py: contextual REINFORCE policy updates, separate backend learning, and tuning.json hook."""
import os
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
        self.assertIn(tw, range(1600, 2900, 100))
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
            self.assertIn("LitHarness RL Writer Tuner: demo", md)
            self.assertIn("Greedy Learned Policy Per Backend", md)


if __name__ == "__main__":
    unittest.main()
