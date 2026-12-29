"""dashboard: finding enabled because-i-needed plugins on each host and showing what they declare."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins" / "dashboard" / "scripts" / "dashboard.py"


def fake_plugin(root, name, entries):
    (root / ".claude-plugin").mkdir(parents=True)
    (root / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": name, "version": "1.0.0"}))
    (root / "dashboard.json").write_text(json.dumps({"entries": entries}))
    return root


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.status = self.tmp / "status.py"
        self.status.write_text("import json,sys\nprint(json.dumps({'value': sys.argv[1], 'source': 'global', "
                               "'project': None, 'global': sys.argv[1]}))\n")
        self.env = {k: v for k, v in os.environ.items() if k != "BECAUSE_I_NEEDED_PLUGIN_DIRS"}
        self.env.update(CLAUDE_CONFIG_DIR=str(self.tmp / "claude"), CODEX_HOME=str(self.tmp / "codex"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_dashboard(self, *args, env=None):
        proc = subprocess.run([sys.executable, str(SCRIPT), *args, "--cwd", str(self.repo), "--json"],
                              env={**self.env, **(env or {})}, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def entry(self, value):
        return {"label": "alpha", "status": [sys.executable, str(self.status), value]}

    def test_claude_reads_installed_and_enabled_plugins(self):
        cache = self.tmp / "claude" / "plugins" / "cache"
        alpha = fake_plugin(cache / "alpha", "alpha", [self.entry("on")])
        other = fake_plugin(cache / "other", "other", [self.entry("x")])
        off = fake_plugin(cache / "off", "off", [self.entry("y")])
        (self.tmp / "claude" / "plugins" / "installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {
            "alpha@because-i-needed": [{"scope": "user", "installPath": str(alpha)}],
            "other@another-market": [{"scope": "user", "installPath": str(other)}],
            "off@because-i-needed": [{"scope": "user", "installPath": str(off)}]}}))
        out = self.run_dashboard("--host", "claude", "--enabled", "alpha@because-i-needed,other@another-market")
        self.assertEqual([(e["plugin"], e["value"]) for e in out["entries"]], [("alpha", "on")])
        self.assertEqual(out["line"], "🔹alpha: on")  # no icon declared: the default
        (self.tmp / "claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"off@because-i-needed": True}}))
        self.assertEqual([e["plugin"] for e in self.run_dashboard("--host", "claude")["entries"]], ["off"])

    def test_claude_never_runs_another_projects_install(self):
        cache = self.tmp / "claude" / "plugins" / "cache"
        value = lambda name: str(fake_plugin(cache / name, "alpha", [self.entry(name)]))
        away = {"scope": "project", "projectPath": str(self.tmp / "elsewhere"), "installPath": value("away")}
        user = {"scope": "user", "installPath": value("user")}
        outer = {"scope": "project", "projectPath": str(self.tmp), "installPath": value("outer")}
        inner = {"scope": "local", "projectPath": str(self.repo), "installPath": value("inner")}
        for installs, want in (([away, user], ["user"]), ([away], []), ([away, user, outer], ["outer"]),
                               ([outer, inner, user], ["inner"])):
            (self.tmp / "claude" / "plugins" / "installed_plugins.json").write_text(json.dumps(
                {"version": 2, "plugins": {"alpha@because-i-needed": installs}}))
            out = self.run_dashboard("--host", "claude", "--enabled", "alpha@because-i-needed")
            self.assertEqual([e["value"] for e in out["entries"]], want)

    def test_codex_reads_config_and_the_newest_cached_version(self):
        cache = self.tmp / "codex" / "plugins" / "cache" / "because-i-needed" / "alpha"
        fake_plugin(cache / "0.9.0", "alpha", [self.entry("old")])
        fake_plugin(cache / "0.10.0", "alpha", [self.entry("new")])
        for header in ('[plugins."alpha@because-i-needed"]', "[plugins.'alpha@because-i-needed']", '[ plugins . "alpha@because-i-needed" ]'):
            (self.tmp / "codex" / "config.toml").write_text(
                header + ' # a note\nenabled = true\n\n[plugins."beta@because-i-needed"]\nenabled = false\n')
            out = self.run_dashboard("--host", "codex")
            self.assertEqual([e["value"] for e in out["entries"]], ["new"], header)

    def test_icons_levels_and_details_are_shown(self):
        root = fake_plugin(self.tmp / "dev" / "alpha", "alpha", [dict(self.entry("on"), icon="🧪"),
                                                                 {"label": "beta", "icon": " ", "status": [
                                                                     sys.executable, "-c", "import json; print(json.dumps("
                                                                     "{'value': '3', 'source': 'project', 'project': '3',"
                                                                     " 'global': None, 'detail': 'two open'}))"]}])
        out = self.run_dashboard("--host", "codex", env={"BECAUSE_I_NEEDED_PLUGIN_DIRS": str(root)})
        self.assertEqual([(e["icon"], e["where"]) for e in out["entries"]], [("🧪", None), ("🔹", "project")])
        self.assertEqual(out["line"], "🧪alpha: on   🔹beta: 3 (project) · two open")

    def test_extra_folders_errors_and_the_dashboard_itself(self):
        alpha = fake_plugin(self.tmp / "dev" / "alpha", "alpha", [self.entry("on")])
        broken = fake_plugin(self.tmp / "dev" / "broken", "broken", [{"label": "broken", "status": ["false"]}])
        me = fake_plugin(self.tmp / "dev" / "dashboard", "dashboard", [self.entry("self")])
        dirs = os.pathsep.join(map(str, (alpha, broken, me)))
        out = self.run_dashboard("--host", "codex", env={"BECAUSE_I_NEEDED_PLUGIN_DIRS": dirs})
        self.assertEqual([(e["plugin"], e["value"]) for e in out["entries"]], [("alpha", "on"), ("broken", "error")])
        self.assertEqual(self.run_dashboard("--host", "codex")["entries"], [])
        self.assertEqual(self.run_dashboard("--host", "codex")["line"], "")

    def test_only_absolute_watched_paths_are_passed_on(self):
        script = self.tmp / "watch.py"
        script.write_text("import json\nprint(json.dumps({'value': 'on', 'source': 'project', 'project': 'on', "
                          "'global': None, 'watch': ['/abs/goal.md', 'relative.md', 3]}))\n")
        alpha = fake_plugin(self.tmp / "dev" / "alpha", "alpha", [{"label": "a", "status": [sys.executable, str(script)]}])
        beta = fake_plugin(self.tmp / "dev" / "beta", "beta", [self.entry("on")])
        dirs = os.pathsep.join(map(str, (alpha, beta)))
        out = self.run_dashboard("--host", "claude", "--enabled", "", env={"BECAUSE_I_NEEDED_PLUGIN_DIRS": dirs})
        self.assertEqual([e["watch"] for e in out["entries"]], [["/abs/goal.md"], []])

    def repository_plugins(self):
        dirs = os.pathsep.join(str(ROOT / "plugins" / p) for p in ("budget", "free-hands", "peer-coding"))
        self.env = {k: v for k, v in self.env.items() if not k.startswith("CXC_")}
        return self.run_dashboard("--host", "claude", "--enabled", "",
                                  env={"BECAUSE_I_NEEDED_PLUGIN_DIRS": dirs, "XDG_CONFIG_HOME": str(self.tmp / "x")})

    def test_the_repository_plugins_show_through_their_declarations(self):
        out = self.repository_plugins()
        self.assertEqual([(e["label"], e["value"]) for e in out["entries"]],
                         [("budget", "off"), ("free-hands", "off"), ("peer-coding", "off"),
                          ("peer workers", "codex terra · claude sonnet"), ("peer reviewers", "codex sol · claude opus")])
        self.assertEqual([e["detail"] for e in out["entries"][3:]], ["effort high", "effort xhigh"])

    def test_peer_models_show_the_project_setting(self):
        (self.repo / ".claude-x-codex").mkdir()
        (self.repo / ".claude-x-codex" / "settings").write_text("codex_reviewer=astra\nreview_effort=max\n")
        reviewers = self.repository_plugins()["entries"][4]
        self.assertEqual((reviewers["value"], reviewers["where"], reviewers["detail"]),
                         ("codex astra · claude opus", "project", "effort max"))


if __name__ == "__main__":
    unittest.main()
