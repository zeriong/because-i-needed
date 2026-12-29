"""Run with python3 -m unittest discover -s tests -v. No installed settings are changed."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "plugins/harness/skills/build/scripts/install-hooks.py"
RESOLVER = ROOT / "plugins/harness/scripts/latest-model.py"
ADAPTERS = {
    "ux-ui": ROOT / "plugins/ux-ui/skills/build/references/host-codex.md",
    "harness": ROOT / "plugins/harness/skills/build/references/host-codex.md",
}


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, env=dict(os.environ))


class HarnessResolverInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bin-newest-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "project with spaces"
        self.repo.mkdir()

    def install(self, host, *flags):
        return run(["python3", str(INSTALLER), "--project", str(self.repo), "--host", host, *flags], self.repo)

    def snapshot(self):
        return {p: p.read_bytes() for p in self.repo.rglob("*") if p.is_file()}

    def test_resolver_is_copied_byte_identical_for_each_host(self):
        expected = RESOLVER.read_bytes()
        for host, hosts in (("claude", ["claude"]), ("codex", ["codex"]), ("both", ["claude", "codex"])):
            with self.subTest(host=host):
                self.setUp()
                result = self.install(host)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in ("claude", "codex"):
                    copy = self.repo / ("." + name) / "scripts/latest-model.py"
                    if name in hosts:
                        self.assertEqual(copy.read_bytes(), expected)
                        self.assertTrue(os.access(copy, os.X_OK))
                    else:
                        self.assertFalse(copy.exists())
                        self.assertFalse((self.repo / ("." + name)).exists())

    def test_resolver_copy_is_idempotent_and_checked(self):
        args = ("--dry-run",)
        for host, name in (("claude", "claude"), ("codex", "codex")):
            target = f".{name}/scripts/latest-model.py"
            dry = self.install(host, *args)
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn(target, json.loads(dry.stdout)["changes"])
            self.assertFalse((self.repo / f".{name}").exists())
            checked = self.install(host, "--check")
            self.assertEqual(checked.returncode, 1)
            self.assertIn(target, json.loads(checked.stdout)["changes"])
        self.assertEqual(self.install("both").returncode, 0)
        before = self.snapshot()
        again = self.install("both")
        self.assertEqual(json.loads(again.stdout)["changed"], [])
        self.assertEqual(self.install("both", "--check").returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_restoring_a_deleted_copy_touches_only_that_file(self):
        self.assertEqual(self.install("both").returncode, 0)
        unrelated = self.repo / ".claude/scripts/review-gate.sh"
        unrelated.write_text("#!/bin/sh\nexit 0\n")
        (self.repo / ".codex/scripts/latest-model.py").unlink()
        before = self.snapshot()
        result = self.install("both")
        self.assertEqual(json.loads(result.stdout)["changed"], [".codex/scripts/latest-model.py"])
        after = self.snapshot()
        self.assertEqual({p: b for p, b in after.items() if p.name != "latest-model.py"},
                         {p: b for p, b in before.items() if p.name != "latest-model.py"})
        self.assertEqual((self.repo / ".codex/scripts/latest-model.py").read_bytes(), RESOLVER.read_bytes())

    def test_differing_resolver_needs_replace_flag(self):
        copy = self.repo / ".codex/scripts/latest-model.py"
        copy.parent.mkdir(parents=True)
        copy.write_text("# customized\n")
        self.assertEqual(self.install("codex").returncode, 2)
        self.assertEqual(copy.read_text(), "# customized\n")
        self.assertFalse((self.repo / ".codex/hooks.json").exists())
        self.assertEqual(self.install("codex", "--replace-hook").returncode, 0)
        self.assertEqual(copy.read_bytes(), RESOLVER.read_bytes())


class CodexAdapterWiringTests(unittest.TestCase):
    def test_each_plugin_ships_the_same_resolver(self):
        expected = RESOLVER.read_bytes()
        for name in ("ux-ui", "harness", "peer-coding"):
            self.assertEqual((ROOT / "plugins" / name / "scripts/latest-model.py").read_bytes(), expected, name)

    def test_adapters_resolve_the_newest_model_before_dispatch(self):
        for name, path in ADAPTERS.items():
            with self.subTest(plugin=name):
                text = path.read_text()
                self.assertIn('scripts/latest-model.py" codex ', text)
                self.assertIn("latest-model:", text)
                self.assertNotIn("main session's resolved model", text)
                self.assertNotIn("main model / effort", text)
                self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", text)

    def test_harness_adapter_defaults_to_the_main_sessions_family(self):
        self.assertIn("newest model of the main session's family", ADAPTERS["harness"].read_text())

    def test_art_directors_run_sonnet_or_terra_at_medium(self):
        plugin = ROOT / "plugins/ux-ui"
        for name in ("ux-ui-art-director", "ux-ui-mobile-art-director"):
            header = (plugin / "agents" / f"{name}.md").read_text().split("---\n")[1].splitlines()
            self.assertIn("model: sonnet", header, name)
            self.assertIn("effort: medium", header, name)
        for skill in ("build", "build-mobile"):
            text = (plugin / "skills" / skill / "SKILL.md").read_text()
            self.assertIn('latest-model.py" claude sonnet --effort medium --project ', text, skill)
            self.assertIn("ANTHROPIC_DEFAULT_SONNET_MODEL", text, skill)
            self.assertIn("Pass no `model` or `effort` in the Agent call", " ".join(text.split()), skill)
        adapter = ADAPTERS["ux-ui"].read_text()
        self.assertIn('codex "${UX_UI_CODEX_REVIEW_MODEL:-terra}" --effort "${UX_UI_CODEX_REVIEW_EFFORT:-medium}"', adapter)
        launch = next(b for b in re.findall(r"```bash\n(.*?)```", adapter, re.S) if "codex exec" in b)
        self.assertIn(" -m <resolved-review-model> -c 'model_reasoning_effort=\"<resolved-review-effort>\"' ", " ".join(launch.split()))
        self.assertIn("| `UX_UI_CODEX_REVIEW_MODEL` | `terra`", adapter)
        self.assertIn("| `UX_UI_CODEX_REVIEW_EFFORT` | `medium` |", adapter)

    def test_harness_generated_workflow_uses_the_project_local_resolver(self):
        workflow = (ROOT / "plugins/harness/skills/build/references/workflow.md").read_text()
        self.assertIn('"$(git rev-parse --show-toplevel)/.codex/scripts/latest-model.py" codex ', workflow)
        self.assertIn('"$(git rev-parse --show-toplevel)/.claude/scripts/latest-model.py" claude ', workflow)
        self.assertNotIn("<plugin>", workflow)
        self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", workflow)
        adapter = ADAPTERS["harness"].read_text()
        self.assertIn('"$(git rev-parse --show-toplevel)/.codex/scripts/latest-model.py" codex ', adapter)

    def test_claude_hosts_check_the_alias_before_dispatch(self):
        skills = (
            ROOT / "plugins/ux-ui/skills/build/SKILL.md",
            ROOT / "plugins/ux-ui/skills/build-mobile/SKILL.md",
            ROOT / "plugins/harness/skills/build/SKILL.md",
        )
        for path in skills:
            with self.subTest(skill=str(path.relative_to(ROOT))):
                text = path.read_text()
                self.assertIn('scripts/latest-model.py" claude ', text)
                self.assertIn("exit 2", text)

    def test_harness_skill_defines_plugin_alias_and_lists_the_resolver(self):
        text = (ROOT / "plugins/harness/skills/build/SKILL.md").read_text()
        self.assertIn("`<plugin>` is `${CLAUDE_PLUGIN_ROOT}`", text)
        self.assertGreaterEqual(text.count(".claude/scripts/latest-model.py"), 3)


if __name__ == "__main__":
    unittest.main()


class PluginPathQuotingTests(unittest.TestCase):
    """A plugin root can contain spaces (Codex under "Application Support"), so every
    `<plugin>/…` path in a skill's shell code must be quoted."""

    def test_code_blocks_quote_plugin_paths(self):
        root = Path(__file__).resolve().parents[1]
        hits = []
        for doc in sorted((root / "plugins").glob("*/skills/**/*.md")):
            shell = None  # None: outside a fence; True/False: inside a shell / other fence
            for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith("```"):
                    shell = stripped[3:] in ("", "bash", "sh", "shell", "zsh") if shell is None else None
                    continue
                if shell and re.search(r'(^|[^"])<plugin>/', line):
                    hits.append(f"{doc.relative_to(root)}:{number}: {line.strip()}")
        self.assertEqual(hits, [], "unquoted <plugin> paths:\n" + "\n".join(hits))

    def test_documented_resolver_line_runs_from_a_path_with_spaces(self):
        root = Path(__file__).resolve().parents[1]
        doc = (root / "plugins/peer-coding/skills/run/references/transport-standalone.md").read_text()
        lines = doc.splitlines()
        at = next(i for i, l in enumerate(lines) if 'latest-model.py" claude "$CXC_CLAUDE_WORKER' in l)
        start = next(i for i in range(at, 0, -1) if lines[i].startswith("```")) + 1
        self.assertEqual(lines[start], "(")
        self.assertIn('scripts/settings.py" env', lines[start + 1])
        with tempfile.TemporaryDirectory(prefix="plugin root ") as temp:
            plugin = Path(temp) / "Application Support" / "peer-coding"
            (plugin / "scripts").mkdir(parents=True)
            for name in ("latest-model.py", "settings.py"):
                shutil.copy2(root / "plugins/peer-coding/scripts" / name, plugin / "scripts")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_DEFAULT_", "CXC_"))}
            env.update(HOME=temp, CLAUDE_CONFIG_DIR=str(Path(temp) / "cfg"), XDG_CONFIG_HOME=str(Path(temp) / "xdg"),
                       LATEST_MODEL_MANAGED_SETTINGS=str(Path(temp) / "managed.json"))
            block = "\n".join(lines[start:at + 1]).replace("<plugin>", str(plugin)).replace("<id>", "T1")
            block = block.replace("<feature>", "f") + '\necho "$M"\n)'
            results = []
            for project_setting in (None, "claude_worker=haiku\n"):
                repo = Path(temp) / ("plain" if project_setting is None else "set")
                (repo / ".claude-x-codex" / "wt" / "T1").mkdir(parents=True)
                if project_setting:
                    (repo / ".claude-x-codex" / "settings").write_text(project_setting)
                results.append(subprocess.run(["bash", "-c", block], cwd=repo, env=env, capture_output=True, text=True))
            # one shell that exports everything, dispatching twice around a settings change
            again = "set -a; export CXC_CLAUDE_WORKER=\n" + block + "\necho claude_worker=opus > .claude-x-codex/settings\n" + block
            twice = subprocess.run(["bash", "-c", again], cwd=Path(temp) / "set", env=env, capture_output=True, text=True)
        # the main tree's project setting reaches the worker even though the block cds into the worktree
        self.assertEqual([(r.returncode, r.stdout.strip()) for r in results], [(0, "sonnet"), (0, "haiku")],
                         [r.stderr for r in results])
        self.assertEqual((twice.returncode, twice.stdout.split()), (0, ["haiku", "opus"]), twice.stderr)
