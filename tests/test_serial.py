"""Serial runs through the real transport with a fake CLI: no test spawns a model."""
import contextlib
from functools import partial
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from litharness import __main__ as cli, files, recall, serial, transport
from tests.test_checks import BIBLE, PLAN
from tests.test_transport import INSTALLED, events, message, reply

PROSE = (
    "Elias braced a boot on the rusted catwalk rail and watched the glowing blue window hover "
    "above the wind-swept cliff while he tried to work out how two skills could sit inside one Slot "
    "without tearing each other apart. He thought about testing the combination right away, grinning "
    "despite the cold rain whipping across his jacket."
)


def plan_for(prompt):
    n = int(re.search(r"Plan chapter (\d+)", prompt)[1])
    return PLAN.replace("0 -> 2 | scene 3", f"{2 * (n - 1)} -> {2 * n} | scene 3")


def draft_for(prompt, extra=""):
    n = int(re.search(r"(?:Write|polishing)\s+chapter (\d+)", prompt)[1])
    words = int(re.search(r"(?:Aim for|of)\s+(\d+) words", prompt)[1])
    return "\n\n".join([PROSE] * 3 + [f"[Installed Skills: {2 * n}]"] + [PROSE] * max(words // 50, 20) + ([extra] if extra else []))


def arc_for(prompt):
    n = int(re.search(r"Chapters (\d+)-", prompt)[1])
    return ("## Premise Anchor & Stakes\nKeep the Ch 1 glitched Slot central.\n"
            "## Core Cast & Trajectories\nElias, Mara Kest, Rook.\n"
            "## Seeds & Payoffs\nLantern Keeper's bronze key pays off by the finale.\n"
            "## 6-Chapter Roadmap\n" + "\n".join(f"Chapter {k}: Beat for chapter {k}." for k in range(n, n + 6)))


class Fake:
    """A CLI that answers by stage; a reply may be a function of the prompt or an exception."""

    def __init__(self, **replies):
        self.replies = {"pitch": BIBLE, "arc": arc_for, "plan": plan_for, "draft": draft_for, "polish": draft_for, **replies}
        self.asked = []

    def __call__(self, argv, input=None, **kwargs):
        prompt = input.decode()
        stage = next(s for s, head in (
            ("pitch", "Develop"), ("arc", "Architect"), ("plan", "Plan"), ("draft", "Write"), ("polish", "You are a"))
            if prompt.startswith(head))
        self.asked.append(stage)
        answer = self.replies[stage]
        answer = answer.pop(0) if isinstance(answer, list) else answer
        if isinstance(answer, Exception):
            return subprocess.CompletedProcess(argv, 1, b"", b"boom")
        text = answer(prompt) if callable(answer) else answer
        if argv[0] == transport.API:
            return subprocess.CompletedProcess(argv, 0, message(text, json.loads(argv[1])["model"]).encode(), b"")
        if "--output-last-message" not in argv:
            return subprocess.CompletedProcess(argv, 0, reply(text, argv[argv.index("--model") + 1]).encode(), b"")
        Path(argv[argv.index("--output-last-message") + 1]).write_bytes(text.encode())
        return subprocess.CompletedProcess(argv, 0, events(text).encode(), b"")


def fast_write(path, value):
    path, data = Path(path), value.encode("utf-8") if isinstance(value, str) else value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return files.sha(data)


class SerialTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        for patcher in (patch.dict(os.environ, {"LITHARNESS_HOME": self.tmp.name}), patch.dict(transport.CLI, INSTALLED),
                        contextlib.redirect_stdout(io.StringIO()),
                        patch.object(files, "write", fast_write),
                        patch.object(transport, "_tempdir", lambda _p: contextlib.nullcontext(str(empty))),
                        patch.object(recall, "embed", lambda texts: [[t.count(c) + 0.1 for c in "aeiou"] for t in texts])):
            patcher.__enter__()
            self.addCleanup(patcher.__exit__, None, None, None)
        self.brief = Path(self.tmp.name) / "slot.txt"
        self.brief.write_bytes(b"System apocalypse. One Slot each; his holds every skill he can take.\n")
        self.root = serial.folder("slot")

    def run_new(self, fake, words=1000):
        return serial.new("slot", self.brief, words, serial.writer(), partial(transport.send, runner=fake))

    def run_next(self, fake, n=1, polish=True):
        return list(serial.next_chapters("slot", n, serial.writer(), partial(transport.send, runner=fake), polish=polish))

    def test_pitch_then_chapters_with_polish_sheet_and_reports(self):
        fake = Fake()
        self.assertEqual(self.run_new(fake).read_bytes(), BIBLE.encode())
        self.assertIn("[Installed Skills: 0]\n", files.read(self.root / "ch00" / "sheet.txt"))
        self.run_next(fake, 2)
        self.assertEqual(fake.asked, ["pitch", "plan", "draft", "polish", "plan", "draft", "polish"])
        self.assertIn("[Installed Skills: 4]\n", files.read(self.root / "ch02" / "sheet.txt"))
        receipt = files.load(next((self.root / "ch01" / "calls").glob("draft-d1/receipt.json")))
        self.assertEqual(receipt["output_sha256"], files.digest(self.root / "ch01" / "final.md"))
        rep = files.read(self.root / "ch01" / "report.md")
        self.assertIn("usage: draws plan 1 of 3, draft 1 of 3, polish 1 of 3; 3 calls", rep)
        self.assertIn("polish-delta:", rep)
        self.assertIn("PREVIOUS CHAPTER", files.read(self.root / "ch02" / "calls" / "plan-d1" / "prompt.txt"))
        self.assertIn("slot: 2 chapters", serial.status("slot"))

    def test_no_polish_skips_polish_stage(self):
        fake = Fake()
        self.run_new(fake)
        self.run_next(fake, 1, polish=False)
        self.assertEqual(fake.asked, ["pitch", "plan", "draft"])
        self.assertEqual(files.read(self.root / "ch01" / "draft.md"), files.read(self.root / "ch01" / "chapter.md"))

    def test_recall_reaches_the_plan_from_chapter_three_and_a_resumed_plan_keeps_its_draws(self):
        fake, real = Fake(), serial.checks.hard
        self.run_new(fake)
        failing = patch.object(serial.checks, "hard", side_effect=lambda stage, *a, **k: ["fields: 0"]
                               if stage == "plan" and k["n"] == 3 else real(stage, *a, **k))
        with failing, self.assertRaisesRegex(serial.Stop, "3 draws failed"):
            self.run_next(fake, 3, polish=False)
        recalled, asked = files.read(self.root / "ch03" / "recall.md"), list(fake.asked)
        chunk = recalled.split("\n\n***\n\n")[0]
        self.assertTrue(chunk.startswith("(Chapter 1)\n"))
        self.assertIn(chunk.split("\n", 1)[1], files.read(self.root / "ch01" / "chapter.md"))
        self.assertNotIn("EARLIER:", files.read(self.root / "ch02" / "calls" / "plan-d1" / "prompt.txt"))
        prompt = files.read(self.root / "ch03" / "calls" / "plan-d1" / "prompt.txt")
        self.assertLess(prompt.index("\nEARLIER:\n"), prompt.index("\nPREVIOUS CHAPTER:\n"))
        self.assertLessEqual(len(prompt), serial.MAX_REQUEST)
        with patch.object(recall, "embed", side_effect=AssertionError("recall is chosen once")), failing, \
                self.assertRaisesRegex(serial.Stop, "3 draws failed"):
            self.run_next(fake, polish=False)
        self.assertEqual((fake.asked, files.read(self.root / "ch03" / "recall.md")), (asked, recalled))

    def wrote(self, chapter):
        receipts = {p.parent.name: files.load(p) for p in (self.root / chapter / "calls").glob("*/receipt.json")}
        return {name: f"{receipt['agent']}:{receipt['effort']}" for name, receipt in receipts.items()}

    def test_the_project_agent_switches_between_any_two_commands(self):
        fake = Fake()
        self.run_new(fake)
        self.assertEqual(serial.writer("claude"), "claude:claude-opus-5-5:medium")
        self.run_next(fake, polish=False)
        serial.writer("codex:gpt-6-astra:high")
        self.run_next(fake, polish=False)
        self.assertEqual([self.wrote(chapter) for chapter in ("ch00", "ch01", "ch02")], [
            {"pitch-d1": "codex:medium"}, {"plan-d1": "claude:medium", "draft-d1": "claude:medium"},
            {"plan-d1": "codex:high", "draft-d1": "codex:high"}])
        with self.assertRaises(ValueError):
            serial.writer("gemini")
        self.assertEqual(serial.writer(), "codex:gpt-6-astra:high")

    def test_a_switched_agent_is_a_changed_input_and_never_adopts_another_agents_call(self):
        fake = Fake(pitch=BIBLE.replace("Iron, Bronze, Silver, Gold", "Iron, Bronze"))
        with self.assertRaises(serial.Stop):
            self.run_new(fake)
        fake.replies["pitch"] = BIBLE
        serial.writer("claude")
        with patch.object(serial, "checked", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.run_new(fake)
        serial.writer("codex:gpt-6-astra:high")
        self.run_new(fake)
        last = files.load(self.root / "manifest.json")["stages"]["ch00/pitch"]["draws"][-1]
        self.assertEqual((last["k"], last["of"], last["agent"]), (4, 6, "codex:gpt-6-astra:high"))
        self.assertEqual({k: v for k, v in self.wrote("ch00").items() if "d4" in k},
                         {"pitch-d4": "claude:medium", "pitch-d4r1": "codex:high"})

    def test_three_failed_draws_stop_with_quotes_and_a_changed_input_opens_draw_four(self):
        fake = Fake(pitch=BIBLE.replace("Iron, Bronze, Silver, Gold", "Iron, Bronze"))
        with self.assertRaisesRegex(serial.Stop, r"3 draws failed\n  pitch-shape: Ladder names fewer than 3 ranks"):
            self.run_new(fake)
        with self.assertRaises(serial.Stop):
            self.run_new(fake)
        self.assertEqual(fake.asked, ["pitch"] * 3)
        files.write(self.root / "brief.md", "System apocalypse, edited by hand.\n")
        fake.replies["pitch"] = BIBLE
        self.run_new(fake)
        self.assertTrue((self.root / "ch00" / "calls" / "pitch-d4" / "final.md").is_file())
        self.assertIn("hand-edited: brief.md", serial.status("slot"))

    def test_a_kill_after_any_write_resumes_without_buying_anything_twice(self):
        for kill_at, pol in ((1, False), (4, False), (6, True), (8, True)):
            home = Path(self.tmp.name) / f"kill-{kill_at}"
            with self.subTest(kill_at=kill_at), patch.dict(os.environ, {"LITHARNESS_HOME": str(home)}):
                fake, writes, real = Fake(), [0], serial.keep
                def keep(*args):
                    writes[0] += 1
                    real(*args)
                    if writes[0] == kill_at:
                        raise KeyboardInterrupt
                with patch.object(serial, "keep", side_effect=keep):
                    for _ in range(3):
                        try:
                            self.run_new(fake, words=1000)
                            self.run_next(fake, polish=pol)
                            break
                        except KeyboardInterrupt:
                            pass
                self.assertEqual(fake.asked, ["pitch", "plan", "draft"] + (["polish"] if pol else []))
                self.assertEqual(serial.status("slot").count("hand-edited"), 0)

    def test_transport_faults_are_retried_twice_and_never_counted_as_draws(self):
        fake = Fake(pitch=[RuntimeError(), RuntimeError(), BIBLE])
        self.run_new(fake)
        self.assertEqual(len(files.load(self.root / "manifest.json")["stages"]["ch00/pitch"]["draws"]), 1)
        self.assertTrue((self.root / "ch00" / "calls" / "pitch-d1r2" / "final.md").is_file())
        fake.replies["plan"] = [RuntimeError()] * 3
        with self.assertRaises(transport.Fault):
            self.run_next(fake)

    def test_spend_limits(self):
        self.assertEqual((serial.DRAWS, serial.RETRIES, serial.MAX_REQUEST, serial.MAX_CHAPTERS), (3, 2, 80_000, 10))
        fake = Fake()
        self.run_new(fake)
        with self.assertRaises(ValueError):
            self.run_next(fake, 11)
        files.write(self.root / "ch00" / "bible.md", BIBLE + "x" * 80_000)
        with self.assertRaisesRegex(ValueError, "over 80000"):
            self.run_next(fake)
        self.assertEqual(fake.asked, ["pitch"])

    def test_redraw_moves_chapters_aside_and_next_plans_again(self):
        fake = Fake()
        self.run_new(fake)
        self.run_next(fake, 2, polish=False)
        aside = serial.redraw("slot", 2)
        self.assertTrue((aside / "ch02" / "chapter.md").is_file())
        self.assertFalse(any(k.startswith("ch02/") for k in files.load(self.root / "manifest.json")["files"]))
        self.assertEqual(serial.done(self.root), 1)
        self.run_next(fake, polish=False)
        self.assertEqual(fake.asked[-2:], ["plan", "draft"])

    def test_polish_flags_unexpected_sheet_regression_in_diagnostics(self):
        fake = Fake(draft=lambda p: "\n\n".join([PROSE] * 13 + ["[Installed Skills: 2]\n[HP: 80/80]\n[Refinement Complete: +2 Level]\n[Effect: redirects spells up to +1 Rank]\n"]))
        self.run_new(fake, words=1000)
        self.run_next(fake, polish=True)
        polish_prompt = files.read(self.root / "ch01" / "calls" / "polish-d1" / "prompt.txt")
        self.assertIn("Continuity check: STATUS SHEET had [HP: 100/100] but draft drops it to 80/80", polish_prompt)
        self.assertIn("draft grants +N to Level inside a summary notice", polish_prompt)
        self.assertNotIn("to Rank inside a summary notice", polish_prompt)
        self.assertIn("Draft is short", polish_prompt)
        self.assertEqual(serial.totals([{"usage": {"input_tokens": 100, "cached_input_tokens": 200, "output_tokens": 10}}])["uncached_input_tokens"], 0)
        (self.root / "ch00" / "sheet.txt").write_text("[Core Seats: 2/3]\n", encoding="utf-8")
        (self.root / "ch01" / "plan.md").write_text("Rise: Core Seats: 2/3 -> 3/3 | scene 2 | fuse\n", encoding="utf-8")
        (self.root / "ch01" / "chapter.md").write_text("[Core Seats: 3/3]\n", encoding="utf-8")
        self.assertTrue(serial._prev_had_rise(self.root, 2, ["Iron", "Bronze"]))
        (self.root / "ch01" / "plan.md").write_text("Rise: Discovery | scene 2 | lore\n", encoding="utf-8")
        self.assertFalse(serial._prev_had_rise(self.root, 2, ["Iron", "Bronze"]))

    def test_draft_recall_and_rolling_arc_roadmap_past_ch06(self):
        fake = Fake(plan=lambda p: plan_for(p).replace("Mara Kest", "Mara Kest, Lantern Keeper") if "chapter 3" in p else plan_for(p))
        self.run_new(fake, words=1000)
        ch1 = "The Lantern Keeper handed Elias a cracked bronze key.\n\n" + PROSE + "\n"
        base = {"state.md": PLAN.split("=== PLAN ===")[0].replace("=== STATE ===\n", ""),
                "plan.md": PLAN.split("=== PLAN ===")[1].strip() + "\n",
                "sheet.txt": files.read(self.root / "ch00" / "sheet.txt"), "report.md": "# ok\n"}
        for k, body in ((1, ch1), (2, "Short stub.\n")):
            (self.root / f"ch{k:02d}").mkdir(parents=True, exist_ok=True)
            for f, txt in (base | {"chapter.md": body}).items():
                (self.root / f"ch{k:02d}" / f).write_text(txt, encoding="utf-8")
        with patch.object(recall, "embed", side_effect=ValueError):
            self.run_next(fake, 1, polish=False)
        d3 = files.read(self.root / "ch03" / "calls" / "draft-d1" / "prompt.txt")
        self.assertIn("EARLIER:", d3)
        self.assertIn("Lantern Keeper handed Elias a cracked bronze key", d3)
        for k in range(4, 7):
            (self.root / f"ch{k:02d}").mkdir(parents=True, exist_ok=True)
            for f, txt in (base | {"chapter.md": "Short stub.\n"}).items():
                (self.root / f"ch{k:02d}" / f).write_text(txt, encoding="utf-8")
        self.run_next(fake, 1, polish=False)
        self.assertIn("Architect the next 6-chapter arc (Chapters 7-12)", files.read(self.root / "ch07" / "calls" / "arc-d1" / "prompt.txt"))
        self.assertTrue((self.root / "ch07" / "arc.md").is_file())
        self.assertIn("ACTIVE ARC:", files.read(self.root / "ch07" / "calls" / "plan-d1" / "prompt.txt"))
        (self.root / "ch07" / "arc.md").write_text("Chapter 8: Return to the Lantern Keeper's bronze key.\n", encoding="utf-8")
        with patch.object(recall, "embed", side_effect=ValueError):
            self.run_next(fake, 1, polish=False)
        self.assertIn("Lantern Keeper handed Elias a cracked bronze key", files.read(self.root / "ch08" / "recall.md"))
        self.assertIn("ACTIVE ARC:", files.read(self.root / "ch08" / "calls" / "plan-d1" / "prompt.txt"))
        self.assertIn("ACTIVE ARC:", files.read(self.root / "ch08" / "calls" / "draft-d1" / "prompt.txt"))
        for k in range(9, 13):
            (self.root / f"ch{k:02d}").mkdir(parents=True, exist_ok=True)
            for f, txt in (base | {"chapter.md": "Short stub.\n"}).items():
                (self.root / f"ch{k:02d}" / f).write_text(txt, encoding="utf-8")
        self.run_next(fake, 1, polish=False)
        a13 = files.read(self.root / "ch13" / "calls" / "arc-d1" / "prompt.txt")
        self.assertIn("PRIOR ARCS:", a13)
        self.assertIn("Lantern Keeper's bronze key", a13)
        self.assertTrue((self.root / "ch13" / "arc.md").is_file())
        self.run_next(fake, 1, polish=True)
        sf_pol = files.read(self.root / "ch14" / "calls" / "polish-d1" / "prompt.txt")
        self.assertNotIn("Current draft rhythm", sf_pol)
        self.assertNotIn("Too few ordinary 'was'", sf_pol)
        files.save(self.root / "tuning.json", {"story_first": False})
        self.run_next(fake, 1, polish=True)
        self.assertIn("Current draft rhythm", files.read(self.root / "ch15" / "calls" / "polish-d1" / "prompt.txt"))


class CliTests(unittest.TestCase):
    def test_spending_verbs_need_the_canary_pin(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"LITHARNESS_HOME": home}), \
                patch.object(transport, "preflight", return_value="codex-cli 2"), \
                patch.object(transport, "native_binary", return_value=Path("codex.exe")), \
                patch.object(cli.files, "box_lock", return_value=Path(home) / "box.lock"), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            files.save(Path(home) / "canary.json", {"codex": {"version": "codex-cli 1"}})
            self.assertEqual(cli.main(["next", "nothing-here"]), 1)
            (Path(home) / "serials" / "slot").mkdir(parents=True)
            self.assertEqual(cli.main(["next", "slot"]), 1)
            files.save(Path(home) / "canary.json", {"codex": {"version": "codex-cli 2"}})
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual((cli.main(["agent", "claude"]), cli.main(["next", "slot"])), (0, 1))
        self.assertEqual(out.getvalue(), "claude:claude-opus-5-5:medium\n")
        self.assertEqual(err.getvalue().count("codex-cli 2 has not passed the canary; run: python -m litharness canary"), 2)

    def test_the_danger_flag_sends_one_command_to_the_api_and_never_becomes_the_project_agent(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"LITHARNESS_HOME": home}), \
                patch.dict(transport.CLI), patch.object(transport, "DANGER", False), \
                patch.object(transport, "post", Fake()) as fake, patch.object(files.os, "fsync"), \
                patch.object(cli.files, "box_lock", return_value=Path(home) / "box.lock"), \
                contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
            brief = Path(home, "slot.txt")
            brief.write_bytes(b"System apocalypse. One Slot each; his holds every skill he can take.\n")
            spend = ["new", "slot", "--brief", str(brief), "--DANGER-API-USE"]
            self.assertEqual(cli.main(spend), 2)
            Path(home, "anthropic-api-key").write_text("sk-ant-test-0000\n")
            self.assertEqual((cli.main(spend), cli.main(["agent", "api"]), cli.main(["agent"])), (0, 2, 0))
            receipt = files.load(Path(home) / "serials" / "slot" / "ch00" / "calls" / "pitch-d1" / "receipt.json")
        self.assertEqual((fake.asked, receipt["agent"], receipt["model"]), (["pitch"], "api", "claude-haiku-5-5"))
        self.assertIn("DANGER: every call of this new bills API credit, by api:claude-haiku-5-5:medium", err.getvalue())


class RecheckTests(unittest.TestCase):
    setUp, run_new, run_next = SerialTests.setUp, SerialTests.run_new, SerialTests.run_next

    def test_a_check_fixed_after_three_failed_draws_adopts_a_stored_answer_without_a_call(self):
        fake = Fake()
        self.run_new(fake)
        real = serial.checks.hard
        with patch.object(serial.checks, "hard", side_effect=lambda stage, *a, **k: ["fields: 0"] if stage == "plan"
                          else real(stage, *a, **k)), self.assertRaisesRegex(serial.Stop, "3 draws failed"):
            self.run_next(fake, polish=False)
        self.run_next(fake, polish=False)
        self.assertEqual(fake.asked, ["pitch", "plan", "plan", "plan", "draft"])
        self.assertIn("rechecked", files.load(self.root / "manifest.json")["stages"]["ch01/plan"]["draws"][0])

    def test_polish_trim_cap_rejects_expanding_a_bloated_draft(self):
        long_ch = "\n\n".join([PROSE] * 35 + ["[Installed Skills: 2]\n"])
        trimmed = "\n\n".join([PROSE] * 25 + ["[Installed Skills: 2]\n"])
        fake = Fake(draft=long_ch, polish=[long_ch + "\n\n" + "\n\n".join([PROSE] * 3), trimmed])
        self.run_new(fake, words=1000)
        self.run_next(fake, polish=True)
        draws = files.load(self.root / "manifest.json")["stages"]["ch01/polish"]["draws"]
        self.assertEqual(len(draws), 2)
        self.assertTrue(any("exceeds polish trim cap" in f for f in draws[0]["fails"]))
        self.assertLess(serial.tells.words(files.read(self.root / "ch01" / "chapter.md")), serial.tells.words(long_ch))
        pol_p = files.read(self.root / "ch01" / "calls" / "polish-d1" / "prompt.txt")
        self.assertIn("priority #1 is cutting length", pol_p)
        self.assertNotRegex(pol_p, r"Low (?:interiority|questioning)")
        huge = "\n\n".join([PROSE] * 45 + ["[Installed Skills: 4]\n"])
        lazy = "\n\n".join([PROSE] * 43 + ["[Installed Skills: 4]\n"])
        crisp = "\n\n".join([PROSE] * 36 + ["[Installed Skills: 4]\n"])
        fake.replies["draft"], fake.replies["polish"] = huge, [lazy, crisp]
        self.run_next(fake, polish=True)
        draws2 = files.load(self.root / "manifest.json")["stages"]["ch02/polish"]["draws"]
        self.assertEqual(len(draws2), 2)
        self.assertTrue(any("exceeds polish trim cap" in f for f in draws2[0]["fails"]))
        d2p = files.read(self.root / "ch02" / "calls" / "polish-d2" / "prompt.txt")
        self.assertIn("RETRY — PREVIOUS ATTEMPT FAILED (MUST FIX FIRST): length:", d2p)
        self.assertLess(d2p.index("RETRY — PREVIOUS ATTEMPT FAILED"), d2p.index("CHAPTER DRAFT TO POLISH:"))
