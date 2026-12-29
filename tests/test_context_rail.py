"""context-rail: the arrival hook, its installer and the record checks."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "plugins" / "context-rail" / "skills" / "build"
HOOK = BUILD / "assets" / "precedent-context.py"
INSTALL = BUILD / "scripts" / "install-hooks.py"
LINT = BUILD / "scripts" / "records-lint.py"
SIZE = BUILD / "scripts" / "resident-size.py"


def run(*argv, stdin=None, cwd=None):
    return subprocess.run([sys.executable, *map(str, argv)], input=stdin, capture_output=True, text=True, cwd=cwd)


def repo(tmp):
    root = Path(tmp)
    (root / "src").mkdir()
    (root / "src" / "a.ts").write_text("x\n")
    (root / "src" / "PRECEDENT.md").write_text("## a.ts\n\n### §k — keep\n- Decision: keep.\n- Forbidden: drop.\n")
    (root / "CLAUDE.md").write_text("# project\n\nRecorded decisions live in `PRECEDENT.md` beside the code.\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    return root


class HookTests(unittest.TestCase):
    def test_self_test_passes(self):
        result = run(HOOK, "--self-test")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("FAIL", result.stdout)

    def test_hook_mode_echoes_event_and_fails_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            event = {"hook_event_name": "PostToolUseFailure", "tool_name": "Bash", "session_id": "t1",
                     "tool_input": {"command": "cat src/a.ts && ls nope"}, "cwd": str(root)}
            out = json.loads(run(HOOK, stdin=json.dumps(event)).stdout)["hookSpecificOutput"]
            self.assertEqual(out["hookEventName"], "PostToolUseFailure")
            self.assertIn("§k", out["additionalContext"])
            self.assertTrue(out["additionalContext"].endswith("and which words of the user called for it."))
            broken = run(HOOK, stdin="not json")
            self.assertEqual((broken.returncode, broken.stdout), (0, ""))

    def test_an_edit_with_no_record_says_where_to_create_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / "lib").mkdir()
            (root / "lib" / "b.ts").write_text("x\n")
            (root / ".claude").mkdir()
            (root / ".claude" / "context-rail.json").write_text("{}")
            event = {"hook_event_name": "PostToolUse", "tool_name": "Read", "session_id": "t2",
                     "tool_input": {"file_path": str(root / "lib" / "b.ts")}, "cwd": str(root)}
            self.assertEqual(run(HOOK, stdin=json.dumps(event)).stdout, "")
            event["tool_name"] = "Edit"
            out = json.loads(run(HOOK, stdin=json.dumps(event)).stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("create lib/PRECEDENT.md with a `## b.ts` section", out)
            self.assertEqual(run(HOOK, stdin=json.dumps(event)).stdout, "")

    def test_worst_case_output_stays_under_the_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            result = run(HOOK, "--max-output", root)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertLess(int(result.stdout.split()[0]), 10000)
        with tempfile.TemporaryDirectory() as plain:  # not a repository: an error, not a pass
            self.assertEqual(run(HOOK, "--max-output", plain).returncode, 2)
            self.assertEqual(run(LINT, "--project", plain).returncode, 2)

    def test_worst_case_follows_the_installed_hosts_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / "lib").mkdir()
            (root / "lib" / "x.dart").write_text("x\n")
            (root / "lib" / "WHY.md").write_text("## x.dart\n\n### §d — d\n- Decision: d.\n")
            for host, settings in (("claude", {"extensions": ["ts"]}), ("codex", {"extensions": ["dart"],
                                                                                "recordFile": "WHY.md"})):
                run(INSTALL, "--project", root, "--host", host)
                (root / f".{host}" / "context-rail.json").write_text(json.dumps(settings))
            for host, worst in (("claude", "src/a.ts"), ("codex", "lib/x.dart")):
                result = run(root / f".{host}" / "hooks" / "precedent-context.py", "--max-output", root)
                self.assertEqual(result.stdout.split()[1], worst, host)
                self.assertEqual(json.loads(run(LINT, "--project", root, "--host", host).stdout)["records"], 1, host)

    def test_a_record_too_long_to_fit_still_arrives_under_the_cap(self):
        for folder, blocks in (("{id}", 200), ("many", 400)):  # a route folder with braces; a long list of line ranges
            with self.subTest(folder), tempfile.TemporaryDirectory() as tmp:
                root = repo(tmp)
                (root / folder).mkdir()
                (root / folder / "d.ts").write_text("x\n")
                (root / folder / "PRECEDENT.md").write_text("".join(
                    f"## d.ts\n\n### §k{i} — k\n- Decision: {'d' * 60}\n\n" for i in range(blocks)))
                event = {"hook_event_name": "PostToolUse", "tool_name": "Read", "session_id": f"long-{folder}-{tmp}",
                         "tool_input": {"file_path": str(root / folder / "d.ts")}, "cwd": str(root)}
                text = json.loads(run(HOOK, stdin=json.dumps(event)).stdout)["hookSpecificOutput"]["additionalContext"]
                self.assertLess(len(text), 10000)
                self.assertIn(f"{folder}/PRECEDENT.md", text)

    def test_several_edits_under_long_paths_stay_under_the_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / ".claude").mkdir()
            (root / ".claude" / "context-rail.json").write_text('{"bodyCap": 7000}')
            files = []
            for i in range(3):
                folder = root / f"{i}{'x' * 190}" / ("y" * 190) / ("z" * 190)
                folder.mkdir(parents=True)
                files.append(folder / "d.ts")
                files[-1].write_text("x\n")
                (folder / "PRECEDENT.md").write_text("".join(
                    f"## d.ts\n\n### §k{n} — k\n- Decision: {'d' * 60}\n\n" for n in range(400)))
            patch = "*** Begin Patch\n" + "".join(
                f"*** Update File: {f.relative_to(root)}\n@@\n-x\n+y\n" for f in files) + "*** End Patch"
            event = {"hook_event_name": "PostToolUse", "tool_name": "apply_patch", "session_id": f"paths-{tmp}",
                     "tool_input": {"command": patch}, "cwd": str(root)}
            text = json.loads(run(HOOK, stdin=json.dumps(event)).stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertLess(len(text), 10000)
            self.assertTrue(text.startswith("context-rail: "))
            self.assertTrue(text.endswith("and which words of the user called for it."))

    def test_a_record_overwritten_while_it_is_being_delivered_arrives_next_time(self):
        spec = importlib.util.spec_from_file_location("precedent_context_race", HOOK)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "a.ts").write_text("x\n")
            record = root / "PRECEDENT.md"
            record.write_text("## a.ts\n\n### §k — k\n- Decision: first.\n")
            real, read = hook.sections, []

            def overwritten_after_the_first_read(path, target):
                out = real(path, target)
                if not read:
                    read.append(1)
                    record.write_text(record.read_text().replace("first.", "second."))
                return out

            event = {"tool_name": "Read", "tool_input": {"file_path": str(root / "a.ts")}, "cwd": str(root),
                     "session_id": f"race-{root.name}"}
            with mock.patch.object(hook, "sections", overwritten_after_the_first_read):
                self.assertIn("first.", hook.respond(dict(event)))
            self.assertIn("second.", hook.respond(dict(event)) or "")
            self.assertIsNone(hook.respond(dict(event)))

    def test_a_compaction_makes_the_installed_hook_deliver_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            run(INSTALL, "--project", root, "--host", "claude")
            hook = root / ".claude" / "hooks" / "precedent-context.py"
            read = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Read", "session_id": "t3",
                               "tool_input": {"file_path": str(root / "src" / "a.ts")}, "cwd": str(root)})
            compact = json.dumps({"hook_event_name": "SessionStart", "source": "compact", "session_id": "t3",
                                  "cwd": str(root)})
            self.assertIn("§k", run(hook, stdin=read).stdout)
            self.assertEqual(run(hook, stdin=read).stdout, "")
            self.assertEqual(run(hook, stdin=compact).stdout, "")
            self.assertIn("§k", run(hook, stdin=read).stdout)


class InstallerTests(unittest.TestCase):
    def test_merges_both_hosts_preserves_settings_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / ".claude").mkdir()
            (root / ".claude" / "settings.json").write_text(json.dumps(
                {"permissions": {"allow": ["Bash(ls)"]},
                 "hooks": {"PostToolUse": [{"matcher": "Write", "hooks": [{"type": "command", "command": "echo x"}]}]}}))
            first = run(INSTALL, "--project", root, "--host", "both", "--extensions", "ts")
            self.assertEqual(first.returncode, 0, first.stderr)
            settings = json.loads((root / ".claude" / "settings.json").read_text())
            self.assertEqual(settings["permissions"], {"allow": ["Bash(ls)"]})
            self.assertEqual(len(settings["hooks"]["PostToolUse"]), 2)
            self.assertEqual(settings["hooks"]["PostToolUseFailure"][0]["matcher"], "Bash")
            self.assertEqual(settings["hooks"]["SessionStart"][0]["matcher"], "compact")
            codex = json.loads((root / ".codex" / "hooks.json").read_text())
            self.assertNotIn("matcher", codex["hooks"]["PostToolUse"][0])
            self.assertNotIn("SessionStart", codex["hooks"])
            self.assertEqual(json.loads((root / ".claude" / "context-rail.json").read_text()), {"extensions": ["ts"]})
            self.assertTrue(os.access(root / ".claude" / "hooks" / "precedent-context.py", os.X_OK))
            check = run(INSTALL, "--project", root, "--host", "both", "--extensions", "ts", "--check")
            self.assertEqual((check.returncode, json.loads(check.stdout)["changes"]), (0, []))

    def test_refuses_a_differing_hook_and_malformed_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            self.assertEqual(run(INSTALL, "--project", root, "--host", "claude").returncode, 0)
            with open(root / ".claude" / "hooks" / "precedent-context.py", "a") as f:
                f.write("# local change\n")
            self.assertEqual(run(INSTALL, "--project", root, "--host", "claude").returncode, 2)
            check = run(INSTALL, "--project", root, "--host", "claude", "--check")  # reported, not an error
            self.assertEqual((check.returncode, json.loads(check.stdout)["hook"]), (1, {"claude": "modified"}))
            (root / ".codex").mkdir()
            (root / ".codex" / "hooks.json").write_text("[1]")
            result = run(INSTALL, "--project", root, "--host", "codex", "--dry-run")
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / ".codex" / "hooks").exists())


    def test_two_hosts_share_one_record_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / ".claude").mkdir()
            settings = {"recordFile": "WHY.md", "fieldLabels": ["결정"]}
            (root / ".claude" / "context-rail.json").write_text(json.dumps(settings))
            run(INSTALL, "--project", root, "--host", "claude")
            self.assertEqual(run(INSTALL, "--project", root, "--host", "codex", "--extensions", "ts,css").returncode, 0)
            codex = json.loads((root / ".codex" / "context-rail.json").read_text())
            self.assertEqual(codex, {**settings, "extensions": ["ts", "css"]})
            check = run(INSTALL, "--project", root, "--host", "both", "--check")
            self.assertEqual((check.returncode, json.loads(check.stdout)["hosts_differ_in"]), (1, ["extensions"]))
            run(INSTALL, "--project", root, "--host", "both", "--extensions", "ts,css")
            check = run(INSTALL, "--project", root, "--host", "both", "--check")
            self.assertEqual((check.returncode, json.loads(check.stdout)["hosts_differ_in"]), (0, []))

    def test_a_new_rail_saves_the_confirmed_record_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / "src" / "PRECEDENT.md").rename(root / "src" / "WHY.md")
            (root / "src" / "WHY.md").write_text("## a.ts\n\n### §k — k\n- 결정: 유지.\n")
            options = ["--project", root, "--host", "both", "--extensions", "ts", "--record-file", "WHY.md",
                       "--field-labels", "결정,금지", "--reason-labels", "이유"]
            dry = json.loads(run(INSTALL, *options, "--dry-run").stdout)
            self.assertEqual(dry["hosts_differ_in"], [])
            self.assertFalse((root / ".claude").exists())
            self.assertEqual(run(INSTALL, *options).returncode, 0)
            for host in ("claude", "codex"):
                settings = json.loads((root / f".{host}" / "context-rail.json").read_text())
                self.assertEqual(settings, {"extensions": ["ts"], "recordFile": "WHY.md", "fieldLabels": ["결정", "금지"],
                                            "reasonLabels": ["이유"]})
                lint = run(LINT, "--project", root, "--host", host)
                self.assertEqual((lint.returncode, json.loads(lint.stdout)["records"]), (0, 1))
            for bad in ("docs/WHY.md", ".."):
                self.assertEqual(run(INSTALL, "--project", root, "--host", "claude", "--record-file", bad).returncode, 2)

    def test_an_unmodified_released_hook_is_upgraded_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            run(INSTALL, "--project", root, "--host", "claude", "--extensions", "ts,css")
            hook = root / ".claude" / "hooks" / "precedent-context.py"
            spec = importlib.util.spec_from_file_location("install_hooks", INSTALL)
            installer = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(installer)
            source = HOOK.read_bytes()
            self.assertNotIn(hashlib.sha256(source).hexdigest(), installer.RELEASED)
            hook.write_bytes(b"old release\n")
            installer.RELEASED[hashlib.sha256(b"old release\n").hexdigest()] = "0.0.9"
            self.assertEqual(installer.hook_state(hook, source), "released 0.0.9")
            for argv in (["--check"], ["--dry-run"], []):
                with mock.patch.object(sys, "argv", ["x", "--project", str(root), "--host", "claude", *argv]), \
                        mock.patch("sys.stdout", io.StringIO()) as out:
                    self.assertEqual(installer.main(), 1 if argv == ["--check"] else 0)
                self.assertIn(".claude/hooks/precedent-context.py", out.getvalue())
            self.assertEqual(hook.read_bytes(), source)
            self.assertEqual(json.loads((root / ".claude" / "context-rail.json").read_text()),
                             {"extensions": ["ts", "css"]})  # an upgrade keeps the project's settings


class RecordCheckTests(unittest.TestCase):
    def test_lint_sees_new_records_and_names_the_hook_never_reaches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / "lib").mkdir()
            (root / "lib" / "b.ts").write_text("x\n")
            (root / "PRECEDENT.md").write_text("## src/a.ts · lib/b.ts\n\n### §two — two\n- Reason: r\n")  # untracked
            data = json.loads(run(LINT, "--project", root).stdout)
            self.assertEqual(data["records"], 2)
            self.assertEqual(data["unreached_names"], ["PRECEDENT.md:1 src/a.ts"])  # src/PRECEDENT.md is nearer
            self.assertEqual(data["blocks_without_decision"], ["PRECEDENT.md:3"])

    def test_lint_flags_orphans_and_blocks_without_a_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            self.assertEqual(run(LINT, "--project", root).returncode, 0)
            with open(root / "src" / "PRECEDENT.md", "a") as f:
                f.write("\n## gone.ts\n\n### §x — x\n- Reason: r\n")
            report = run(LINT, "--project", root)
            self.assertEqual(report.returncode, 1)
            data = json.loads(report.stdout)
            self.assertEqual(len(data["orphan_headings"]), 1)
            self.assertEqual(len(data["blocks_without_decision"]), 1)

    def test_lint_accepts_a_qualified_decision_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            with open(root / "src" / "PRECEDENT.md", "a") as f:
                f.write("\n### §q — qualified\n- Decision (range): clamp.\n\n### §w — wording\n- Decisive: no.\n")
            data = json.loads(run(LINT, "--project", root).stdout)
            self.assertEqual(len(data["blocks_without_decision"]), 1)
            self.assertTrue(data["blocks_without_decision"][0].endswith(":10"))

    def test_resident_size_fails_on_growth_in_characters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            before = Path(tmp) / "before.json"
            before.write_text(run(SIZE, "--project", root).stdout)
            self.assertEqual(run(SIZE, "--project", root, "--compare", before).returncode, 0)
            with open(root / "CLAUDE.md", "a") as f:
                f.write("한\n")
            self.assertEqual(run(SIZE, "--project", root, "--compare", before).returncode, 1)


    def test_resident_size_counts_new_files_and_each_host_on_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            before = Path(tmp) / "before.json"
            before.write_text(run(SIZE, "--project", root).stdout)
            (root / "CLAUDE.md").write_text("# p\n")
            (root / "src" / "AGENTS.md").write_text("# short\n")  # not added to git; the total still shrinks
            result = run(SIZE, "--project", root, "--compare", before)
            delta = json.loads(result.stdout)["delta"]
            self.assertLess(delta["_total"]["chars"], 0)
            self.assertGreater(delta["_codex"]["chars"], 0)
            self.assertEqual(result.returncode, 1)

    def test_lint_flags_a_heading_whose_path_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = repo(tmp)
            (root / "src" / "PRECEDENT.md").write_text("## old/a.ts\n\n### §k — keep\n- Decision: keep.\n")
            result = run(LINT, "--project", root)
            self.assertEqual(json.loads(result.stdout)["stale_paths"], ["src/PRECEDENT.md:1 old/a.ts"])
            self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
