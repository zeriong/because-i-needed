"""budget: the user-level threshold and the Codex gate (rollout reading, deny, answer)."""
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins" / "budget" / "scripts"
QUESTION = "지정한 80%에 도달했습니다, 작업을 이어서 진행하시겠어요?"


RESETS = int(time.time()) + 3 * 86400


def limits(used, resets=RESETS, minutes=10080):
    return {"limit_id": "codex", "primary": {"used_percent": used, "window_minutes": minutes, "resets_at": resets},
            "secondary": None}


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.xdg = self.tmp / "xdg"
        self.sessions = self.tmp / "codex" / "sessions" / "2026" / "10" / "14"
        self.sessions.mkdir(parents=True)
        self.env = {**os.environ, "XDG_CONFIG_HOME": str(self.xdg)}

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)])

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "budget.py"), *args], env=self.env, capture_output=True,
                              text=True)

    def rollout(self, name, *records):
        path = self.sessions / f"rollout-2026-10-14T00-00-00-{name}.jsonl"
        lines = [json.dumps({"timestamp": ts, "type": "event_msg", "payload": {"type": "token_count",
                                                                              "rate_limits": rl}})
                 for ts, rl in records]
        path.write_text("\n".join([json.dumps({"timestamp": "x", "type": "session_meta"})] + lines) + "\n")
        return path

    def gate(self, mode, payload):
        proc = subprocess.run([sys.executable, str(SCRIPTS / "gate.py"), mode], input=json.dumps(payload),
                              env=self.env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def test_threshold_is_set_cleared_and_validated(self):
        self.assertEqual(json.loads(self.cli("status", "--json").stdout)["value"], "off")
        self.assertEqual(self.cli("set", "80").returncode, 0)
        state = json.loads(self.cli("status", "--json").stdout)
        self.assertEqual((state["value"], state["source"], state["global"], state["project"]), ("80%", "global", "80%", None))
        for bad in (["set", "0"], ["set", "101"], ["set", "x"], ["set"], ["nope"]):
            self.assertEqual(self.cli(*bad).returncode, 2, bad)
        (self.xdg / "because-i-needed" / "budget.json").write_text('{"percent": true}')
        self.assertEqual(json.loads(self.cli("status", "--json").stdout)["value"], "off")
        self.cli("set", "70")
        self.assertEqual(self.cli("off").returncode, 0)
        self.assertEqual(json.loads(self.cli("status", "--json").stdout)["value"], "off")

    def test_gate_denies_past_the_threshold_from_the_newest_rollout(self):
        self.cli("set", "80")
        own = self.rollout("own")  # a fresh session: no rate-limit record yet (budget-lab B01)
        self.rollout("other", ("2026-10-14T01:00:00Z", limits(50)), ("2026-10-14T02:00:00Z", limits(85)))
        out = self.gate("pretool", {"session_id": "s-1", "transcript_path": str(own)})
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn(QUESTION, reason)
        pending = json.loads((self.xdg / "because-i-needed" / "budget" / "pending" / "s-1.json").read_text())
        self.assertIs(pending["open"], True)
        usage = json.loads((self.xdg / "because-i-needed" / "budget" / "usage.json").read_text())
        self.assertEqual((usage["kind"], usage["used"], usage["host"]), ("seven_day", 85, "codex"))
        self.assertEqual(json.loads(self.cli("status", "--json").stdout)["detail"], "7d now 85%")

    def test_answers_unlock_or_hold(self):
        self.cli("set", "80")
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(90)))
        payload = {"session_id": "s-2", "transcript_path": str(own)}
        self.assertIsNotNone(self.gate("pretool", payload))
        hold = self.gate("prompt", {**payload, "prompt": "아니오"})
        self.assertIn("has not confirmed", hold["hookSpecificOutput"]["additionalContext"])
        self.assertIsNotNone(self.gate("pretool", payload))
        go = self.gate("prompt", {**payload, "prompt": " 예 "})
        self.assertIn("chose to continue", go["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.gate("pretool", payload))
        self.assertIsNone(self.gate("prompt", {**payload, "prompt": "다음 작업"}))  # nothing pending: no note
        self.rollout("own", ("2026-10-14T02:00:00Z", limits(91, resets=RESETS + 1)))  # Codex's reset time jitters
        self.assertIsNone(self.gate("pretool", payload))
        self.rollout("own", ("2026-10-14T02:00:00Z", limits(91, resets=RESETS + 7 * 86400)))  # a new window asks again
        self.assertIsNotNone(self.gate("pretool", payload))

    def test_same_window_tolerates_seconds_and_reads_both_formats(self):
        sys.path.insert(0, str(SCRIPTS))
        import budget
        self.assertTrue(budget.same_window(1800000000, 1800000001))
        self.assertTrue(budget.same_window("2026-10-14T13:00:00.000Z", "2026-10-14T13:00:05Z"))
        self.assertFalse(budget.same_window(1800000000, 1800018000))  # five hours later: a new window
        for a, b in ((None, 1), ("x", "x"), (True, True)):
            self.assertFalse(budget.same_window(a, b))

    def test_an_open_question_ends_when_it_no_longer_applies(self):
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(90)))
        pending = self.xdg / "because-i-needed" / "budget" / "pending" / "s-4.json"
        payload = {"session_id": "s-4", "transcript_path": str(own)}

        def ask():
            self.rollout("own", ("2026-10-14T02:00:00Z", limits(90)))
            self.cli("set", "80")
            self.assertIsNotNone(self.gate("pretool", payload))
            self.assertIs(json.loads(pending.read_text())["open"], True)

        ask()
        self.cli("off")  # free-hands reads the file itself, so turning budget off removes it at once
        self.assertFalse(pending.exists())
        self.assertIsNone(self.gate("prompt", {**payload, "prompt": "다음 작업"}))
        ask()
        self.cli("set", "95")  # a raised threshold
        self.assertIsNone(self.gate("prompt", {**payload, "prompt": "다음 작업"}))
        self.assertFalse(pending.exists())
        ask()
        self.rollout("own", ("2026-10-14T03:00:00Z", limits(3, resets=RESETS + 7 * 86400)))  # the next window
        self.assertIsNone(self.gate("pretool", payload))
        self.assertFalse(pending.exists())
        ask()
        pending.write_text(json.dumps({**json.loads(pending.read_text()), "resets_at": int(time.time()) - 60}))
        self.assertIsNone(self.gate("prompt", {**payload, "prompt": "예"}))  # the window is over: nothing to confirm
        self.assertFalse(pending.exists())

    def test_budget_itself_can_be_changed_while_the_gate_holds(self):
        self.cli("set", "80")
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(90)))
        payload = {"session_id": "s-6", "transcript_path": str(own), "tool_name": "Bash"}
        script = SCRIPTS / "budget.py"

        def call(command):
            return self.gate("pretool", {**payload, "tool_input": {"command": command}})

        self.assertIsNotNone(call(f'python3 "{script}" off'))  # the agent's own idea: held
        note = self.gate("prompt", {**payload, "prompt": "$budget:mode off"})["hookSpecificOutput"]["additionalContext"]
        self.assertIn(str(script), note)
        for held in (f'python3 "{script}" off; ls', f'python3 "{script}" off && ls', f'python3 "{script}" set 90 $(ls)',
                     "python3 /elsewhere/budget.py off", f'cat "{script}"'):
            self.assertIsNotNone(call(held), held)
        self.assertIsNotNone(call(f'python3 "{script}" set 95'))  # the user said off, not a number
        self.assertIsNone(call(f'python3 "{script}" status'))
        self.assertIsNone(call(f'python3 "{script}" off'))
        self.cli("set", "80")
        for prompt in ("budget를 꺼 줘", "budget을 off로 바꿔줘", "budgetをoffにして", "把budget关掉"):
            self.gate("prompt", {**payload, "prompt": prompt})
            self.assertIsNone(call(f'python3 "{script}" off'), prompt)
        self.gate("prompt", {**payload, "prompt": "Show budget status and clear the terminal."})
        self.assertIsNone(call(f'python3 "{script}" status'))
        self.assertIsNotNone(call(f'python3 "{script}" off'))  # "clear" is about the terminal
        self.gate("prompt", {**payload, "prompt": "$budget:mode 95"})
        for held in ("set 100", "off"):
            self.assertIsNotNone(call(f'python3 "{script}" {held}'), held)
        self.assertIsNone(call(f'python3 "{script}" set 95'))
        self.gate("prompt", {**payload, "prompt": "다음 작업"})  # another subject: the exception is over
        self.assertIsNotNone(call(f'python3 "{script}" off'))

    def test_both_hosts_read_a_budget_request_with_the_same_patterns(self):
        module = (SCRIPTS.parent / "hooks" / "register.ts").read_text()
        gate = (SCRIPTS / "gate.py").read_text()
        for name in ("ABOUT_BUDGET", "ASKS_OFF"):
            ours = re.search(rf'^{name} = re\.compile\(r"(.+)", re\.I \| re\.A\)$', gate, re.M).group(1)
            theirs = re.search(rf"^const {name} = /(.+)/i$", module, re.M).group(1)
            self.assertEqual(ours, theirs, name)

    def test_a_newer_reading_ends_the_question_at_the_next_prompt(self):
        self.cli("set", "70")
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(85)))
        payload = {"session_id": "s-7", "transcript_path": str(own)}
        self.assertIsNotNone(self.gate("pretool", payload))
        self.rollout("other", ("2026-10-14T03:00:00Z", limits(45)))
        self.assertIsNone(self.gate("prompt", {**payload, "prompt": "다음 작업"}))
        self.assertFalse((self.xdg / "because-i-needed" / "budget" / "pending" / "s-7.json").exists())

    def test_only_a_running_seven_day_window_counts(self):
        self.cli("set", "80")
        past = int(time.time()) - 60
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(99, resets=past)))
        payload = {"session_id": "s-5", "transcript_path": str(own)}
        self.assertIsNone(self.gate("pretool", payload))
        self.rollout("own", ("2026-10-14T02:00:00Z", limits(99)), ("2026-10-14T03:00:00Z", limits(1, minutes=300)))
        self.assertIsNotNone(self.gate("pretool", payload))  # a later record with only the 5-hour window hides nothing
        usage = self.xdg / "because-i-needed" / "budget" / "usage.json"
        usage.write_text(json.dumps({"kind": "seven_day", "used": 99, "resets_at": past, "host": "codex"}))
        self.assertIsNone(json.loads(self.cli("status", "--json").stdout)["detail"])

    def test_gate_stays_out_of_the_way(self):
        own = self.rollout("own", ("2026-10-14T02:00:00Z", limits(90)))
        payload = {"session_id": "s-3", "transcript_path": str(own)}
        self.assertIsNone(self.gate("pretool", payload))  # no threshold set
        self.cli("set", "95")
        self.assertIsNone(self.gate("pretool", payload))  # under the threshold
        self.rollout("own", ("2026-10-14T02:00:00Z", limits(99, minutes=300)))
        self.assertIsNone(self.gate("pretool", payload))  # Codex's gate reads the 7-day window only
        for bad in ({"session_id": "a b", "transcript_path": str(own)}, {"transcript_path": str(own)}, {}):
            self.assertIsNone(self.gate("pretool", bad))
        proc = subprocess.run([sys.executable, str(SCRIPTS / "gate.py"), "pretool"], input="{broken", env=self.env,
                              capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
