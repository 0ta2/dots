#!/usr/bin/env python3
"""一時 HOME とスタブで sync の順序・失敗・再実行を検証する。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
REAL_MISE = shutil.which("mise")
REAL_CHEZMOI = shutil.which("chezmoi")
REAL_JQ = shutil.which("jq")
REAL_GIT = shutil.which("git")

STUB = r'''#!/usr/bin/python3
import json, os, pathlib, shutil, subprocess, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
root = pathlib.Path(os.environ["TEST_ROOT"])
home = pathlib.Path(os.environ["HOME"])
log = pathlib.Path(os.environ["TEST_LOG"])
event = [name] + args
with log.open("a") as f:
    f.write(json.dumps(event) + "\n")
token = name + " " + " ".join(args)
if os.environ.get("FAIL") == token or (os.environ.get("FAIL_PREFIX") and token.startswith(os.environ["FAIL_PREFIX"])):
    sys.exit(23)
if name == "git":
    if os.environ.get("USE_REAL_GIT"):
        os.execv(os.environ["REAL_GIT"], [os.environ["REAL_GIT"]] + args)
    if args == ["status", "--porcelain"]:
        print(os.environ.get("DIRTY", ""), end="")
    elif args == ["pull", "--ff-only"] and os.environ.get("UPDATE"):
        update = pathlib.Path(os.environ["UPDATE"])
        for source in update.rglob("*"):
            if source.is_file():
                target = root / source.relative_to(update)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
elif name == "chezmoi":
    args = args[1:]  # --source=...
    if args[0] == "execute-template":
        print(home / "Brewfile" if os.environ.get("GUEST") else root / "Brewfile", end="")
    elif args[0] == "managed":
        print(os.environ["MANAGED"], end="")
    elif args[0] == "cat":
        print(os.environ["SETTINGS"], end="")
    elif args == ["apply"]:
        target = home / ".claude/settings.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(os.environ["SETTINGS"])
elif name == "mise":
    if args[0] == "run":
        if os.environ.get("USE_REAL_MISE"):
            os.execv(os.environ["REAL_MISE"], [os.environ["REAL_MISE"]] + args)
        os.execv("/bin/bash", ["bash", str(root / "scripts/sync.sh"), "--after-pull"])
    elif args[0] == "exec":
        os.execvp(args[2], args[2:])
elif name == "claude":
    state = home / "installed.json"
    installed = json.loads(state.read_text()) if state.exists() else []
    markets_file = home / "marketplaces.json"
    markets = json.loads(markets_file.read_text()) if markets_file.exists() else []
    if args == ["plugin", "list", "--json"]:
        print(os.environ.get("PLUGIN_JSON", json.dumps(installed)))
    elif args == ["plugin", "marketplace", "list", "--json"]:
        print(json.dumps(markets))
    elif args[:3] == ["plugin", "marketplace", "add"]:
        markets.append({"name": "custom"})
        markets_file.write_text(json.dumps(markets))
    elif args[:2] == ["plugin", "install"]:
        installed.append({"id": args[2], "scope": "user"})
        state.write_text(json.dumps(installed))
elif name == "brew":
    assert args[:3] == ["bundle", "install", "--upgrade"]
    assert os.environ["HOMEBREW_NO_INSTALL_CLEANUP"] == "1"
    assert "HOMEBREW_BUNDLE_INSTALL_CLEANUP" not in os.environ
    assert "HOMEBREW_BUNDLE_FORCE_INSTALL_CLEANUP" not in os.environ
elif name == "npx":
    assert args == ["--yes", "skills", "add", "herdrdev/herdr", "--skill", "herdr",
                    "--global", "--agent", "claude-code", "--agent", "codex", "--yes"]
'''

def isolated(home):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("MISE_", "XDG_", "HOMEBREW_", "CLAUDE_", "CODEX_", "GIT_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               XDG_DATA_HOME=str(home / ".local/share"), XDG_CACHE_HOME=str(home / ".cache"),
               XDG_STATE_HOME=str(home / ".local/state"),
               MISE_CONFIG_DIR=str(home / ".config/mise"),
               MISE_DATA_DIR=str(home / ".local/share/mise"),
               MISE_CACHE_DIR=str(home / ".cache/mise"),
               MISE_STATE_DIR=str(home / ".local/state/mise"),
               MISE_YES="1", MISE_COLOR="0", MISE_AUTO_INSTALL="0",
               MISE_TRUSTED_CONFIG_PATHS=str(home.parent))
    return env


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="dots-sync-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.home = self.base / "home"
        self.root = self.base / "repo with spaces"
        self.bin = self.base / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        (self.root / "scripts/codex-config-sync").mkdir(parents=True)
        for name in ["scripts/sync.sh", "scripts/sync-claude-plugins.sh", "mise.toml"]:
            shutil.copyfile(ROOT / name, self.root / name)
        (self.root / "Brewfile").touch()
        (self.home / "Brewfile").touch()
        codex = self.root / "scripts/codex-config-sync/sync.py"
        codex.write_text('#!/bin/bash\nexec codex-merge\n')
        codex.chmod(0o755)
        for name in ["git", "chezmoi", "mise", "brew", "npx", "claude", "codex-merge"]:
            target = self.bin / name
            target.write_text(STUB)
            target.chmod(0o755)
        (self.bin / "jq").symlink_to(REAL_JQ)
        self.env = isolated(self.home)
        self.env.update(PATH=str(self.bin) + ":/usr/bin:/bin", TEST_ROOT=str(self.root),
                        TEST_LOG=str(self.base / "events"), REAL_MISE=REAL_MISE, REAL_GIT=REAL_GIT,
                        MANAGED=".config/mise/config.toml\n.agents/skills/dig/SKILL.md\n.claude/skills/dig\n.claude/settings.json\n",
                        SETTINGS=json.dumps({
                            "enabledPlugins": {"one@custom": True, "off@custom": False},
                            "extraKnownMarketplaces": {"custom": {"source": {"source": "github", "repo": "owner/plugins"}}}
                        }),
                        HOMEBREW_BUNDLE_INSTALL_CLEANUP="1",
                        HOMEBREW_BUNDLE_FORCE_INSTALL_CLEANUP="1")

    def run_sync(self, **changes):
        env = dict(self.env, **changes)
        command = [REAL_MISE, "run", "sync"] if env.get("ENTRY_MISE") else ["/bin/bash", str(self.root / "scripts/sync.sh")]
        result = subprocess.run(command,
                                cwd=self.root, env=env, text=True, capture_output=True)
        log = Path(self.env["TEST_LOG"])
        events = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return result, events

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_order_and_repeat(self):
        result, events = self.run_sync()
        self.assert_success(result)
        steps = []
        for e in events:
            if e[:2] == ["chezmoi", "--source=" + str(self.root)] and e[2] == "apply":
                steps.append("config" if any(".config/mise/" in p for p in e) else
                             "skills" if len(e) > 3 else "apply")
            elif e[:3] == ["git", "pull", "--ff-only"]:
                steps.append("pull")
            elif e[0] in ["brew", "npx", "codex-merge"]:
                steps.append(e[0])
            elif e[:2] in [["mise", "install"], ["mise", "upgrade"], ["mise", "prune"]]:
                steps.append(e[1])
            elif e[:3] == ["claude", "plugin", "install"]:
                steps.append("plugin")
        self.assertEqual(steps, ["pull", "config", "brew", "install", "upgrade",
                                 "skills", "npx", "apply", "plugin", "codex-merge", "prune"])
        self.assertIn(["mise", "upgrade", "--no-prune"], events)
        self.assertEqual(events[-1], ["mise", "prune", "--tools"])
        before = len(events)
        result, events = self.run_sync()
        self.assert_success(result)
        self.assertFalse(any(e[:3] == ["claude", "plugin", "install"] for e in events[before:]))

    def test_failures_never_prune(self):
        for fail in ["git status", "git pull", "chezmoi --source=" + str(self.root) + " managed",
                     "chezmoi --source=" + str(self.root) + " apply --parent-dirs -- " + str(self.home / ".config/mise"),
                     "chezmoi --source=" + str(self.root) + " apply --parent-dirs -- " + str(self.home / ".agents/skills"),
                     "chezmoi --source=" + str(self.root) + " cat",
                     "brew bundle", "mise install", "mise upgrade", "npx ",
                     "claude plugin list", "claude plugin marketplace add", "claude plugin install",
                     "codex-merge"]:
            with self.subTest(fail=fail):
                Path(self.env["TEST_LOG"]).unlink(missing_ok=True)
                (self.home / "installed.json").unlink(missing_ok=True)
                (self.home / "marketplaces.json").unlink(missing_ok=True)
                result, events = self.run_sync(FAIL_PREFIX=fail)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse(any(e[:2] == ["mise", "prune"] for e in events))

    def test_full_apply_failure_never_prunes(self):
        result, events = self.run_sync(FAIL="chezmoi --source=" + str(self.root) + " apply")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(e[:2] == ["mise", "prune"] for e in events))

    def test_dirty_and_missing_brewfile_stop_before_pull(self):
        result, events = self.run_sync(DIRTY=" M README.md")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(["git", "pull", "--ff-only"], events)
        Path(self.env["TEST_LOG"]).unlink()
        (self.home / "Brewfile").unlink()
        result, events = self.run_sync(GUEST="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(["git", "pull", "--ff-only"], events)

    def test_guest_excludes_personal_plugins_and_skills(self):
        result, events = self.run_sync(GUEST="1",
            MANAGED=".config/mise/config.toml\n.agents/skills/dig/SKILL.md\n")
        self.assert_success(result)
        self.assertFalse(any(e[0] == "claude" for e in events))
        self.assertIn(["brew", "bundle", "install", "--upgrade", "--file=" + str(self.home / "Brewfile")], events)
        self.assertFalse(any("brainstorming" in p for e in events for p in e))

    def test_no_mise_target_stops(self):
        result, events = self.run_sync(MANAGED=".agents/skills/dig/SKILL.md\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(e[0] == "brew" for e in events))

    def test_malformed_plugin_list_blocks_prune(self):
        result, events = self.run_sync(PLUGIN_JSON="{}")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(e[:2] == ["mise", "prune"] for e in events))

    def test_project_plugin_does_not_hide_missing_user_install(self):
        (self.home / "installed.json").write_text('[{"id":"one@custom","scope":"project"}]')
        result, events = self.run_sync()
        self.assert_success(result)
        self.assertIn(["claude", "plugin", "install", "one@custom", "--scope", "user"], events)

    def test_real_mise_reloads_updated_task_and_script(self):
        update = self.base / "updated"
        (update / "scripts").mkdir(parents=True)
        new_task = (ROOT / "mise.toml").read_text().replace(
            "run = 'bash \"{{vars.source}}/scripts/sync.sh\"'",
            "run = 'bash \"{{vars.source}}/scripts/new-sync.sh\"'")
        (update / "mise.toml").write_text(new_task)
        (update / "scripts/new-sync.sh").write_text(
            '#!/bin/bash\nprintf "updated-definition\\n" > "$HOME/updated"\n')
        result, events = self.run_sync(USE_REAL_MISE="1", UPDATE=str(update))
        self.assert_success(result)
        self.assertEqual((self.home / "updated").read_text(), "updated-definition\n")
        self.assertFalse(any(e[0] == "brew" for e in events))

    def test_actual_mise_public_entries_and_prune_setting(self):
        env = dict(self.env, PATH="/usr/bin:/bin", MISE_TRUSTED_CONFIG_PATHS=str(self.base))
        result = subprocess.run([REAL_MISE, "tasks", "ls", "--no-global", "--name-only"],
                                cwd=self.root, env=env, text=True, capture_output=True)
        self.assert_success(result)
        self.assertEqual(set(result.stdout.splitlines()), {
            "sync", "chezmoi:apply", "chezmoi:add", "chezmoi:template",
            "chezmoi:diff", "chezmoi:status", "security:sshd-harden"})
        result = subprocess.run([REAL_MISE, "settings", "get", "upgrade.auto_prune"],
                                cwd=self.root, env=env, text=True, capture_output=True)
        self.assert_success(result)
        self.assertEqual(result.stdout.strip(), "false")

    def test_actual_mise_keeps_fixed_version_and_defers_prune(self):
        env = dict(self.env, PATH="/usr/bin:/bin")
        plugin = self.base / "fixture-plugin/bin"
        plugin.mkdir(parents=True)
        for name, script in {
            "list-all": 'echo "1.0.0 2.0.0"',
            "download": "exit 0",
            "install": 'mkdir -p "$ASDF_INSTALL_PATH/bin"\nprintf "#!/bin/sh\\nexit 0\\n" > "$ASDF_INSTALL_PATH/bin/fixture"\nchmod +x "$ASDF_INSTALL_PATH/bin/fixture"',
        }.items():
            path = plugin / name
            path.write_text("#!/bin/sh\n" + script + "\n")
            path.chmod(0o755)
        self.git(plugin.parent, "init")
        self.git(plugin.parent, "config", "user.name", "Test")
        self.git(plugin.parent, "config", "user.email", "test@example.invalid")
        self.git(plugin.parent, "add", ".")
        self.git(plugin.parent, "commit", "-m", "fixture plugin")
        config = self.root / "mise.toml"
        config.write_text(config.read_text() + '\n[tools]\n"asdf:fixture" = "1.0.0"\n' +
                          '\n[plugins]\nfixture = "' + plugin.parent.as_uri() + '"\n')
        before = config.read_text()
        for args in [["install", "asdf:fixture@1.0.0"], ["install", "asdf:fixture@2.0.0"],
                     ["upgrade", "--no-prune"], ["tasks", "ls", "--name-only"]]:
            result = subprocess.run([REAL_MISE] + args, cwd=self.root, env=env,
                                    text=True, capture_output=True)
            self.assert_success(result)
        installs = {}
        for version in ["1.0.0", "2.0.0"]:
            result = subprocess.run([REAL_MISE, "where", "asdf:fixture@" + version],
                                    cwd=self.root, env=env, text=True, capture_output=True)
            self.assert_success(result)
            installs[version] = Path(result.stdout.strip())
            self.assertTrue(installs[version].is_dir())
        self.assertEqual(config.read_text(), before)
        result = subprocess.run([REAL_MISE, "exec", "--", "fixture"], cwd=self.root,
                                env=env, text=True, capture_output=True)
        self.assert_success(result)
        result = subprocess.run([REAL_MISE, "prune", "--tools"], cwd=self.root,
                                env=env, text=True, capture_output=True)
        self.assert_success(result)
        self.assertTrue(installs["1.0.0"].is_dir())
        self.assertFalse(installs["2.0.0"].exists())

    def git(self, cwd, *args):
        result = subprocess.run([REAL_GIT] + list(args), cwd=cwd, env=self.env,
                                text=True, capture_output=True)
        self.assert_success(result)
        return result.stdout.strip()

    def prepare_remote(self):
        remote = self.base / "remote.git"
        self.git(self.base, "init", "--bare", str(remote))
        self.git(self.root, "init")
        for key, value in [("user.name", "Test"), ("user.email", "test@example.invalid")]:
            self.git(self.root, "config", key, value)
        self.git(self.root, "add", ".")
        self.git(self.root, "commit", "-m", "fixture")
        self.git(self.root, "remote", "add", "origin", str(remote))
        self.git(self.root, "push", "-u", "origin", "HEAD")
        upstream = self.base / "upstream"
        self.git(self.base, "clone", str(remote), str(upstream))
        for key, value in [("user.name", "Test"), ("user.email", "test@example.invalid")]:
            self.git(upstream, "config", key, value)
        return upstream

    def test_actual_git_pull_restarts_updated_mise_definition(self):
        upstream = self.prepare_remote()
        config = upstream / "mise.toml"
        config.write_text(config.read_text().replace(
            "run = 'bash \"{{vars.source}}/scripts/sync.sh\"'",
            "run = 'bash \"{{vars.source}}/scripts/new-sync.sh\"'"))
        (upstream / "scripts/new-sync.sh").write_text('echo updated > "$HOME/updated"\n')
        self.git(upstream, "add", ".")
        self.git(upstream, "commit", "-m", "updated definition")
        self.git(upstream, "push")
        result, events = self.run_sync(USE_REAL_MISE="1", USE_REAL_GIT="1", ENTRY_MISE="1")
        self.assert_success(result)
        self.assertEqual((self.home / "updated").read_text(), "updated\n")
        self.assertEqual(self.git(self.root, "rev-parse", "HEAD"), self.git(upstream, "rev-parse", "HEAD"))
        self.assertFalse(any(e[0] == "brew" for e in events))

    def test_actual_git_divergence_stops_before_apply(self):
        upstream = self.prepare_remote()
        for repo in [self.root, upstream]:
            (repo / "Brewfile").write_text(str(repo) + "\n")
            self.git(repo, "add", "Brewfile")
            self.git(repo, "commit", "-m", "diverge")
        self.git(upstream, "push")
        result, events = self.run_sync(USE_REAL_GIT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(e[0] == "brew" or e[:2] == ["mise", "prune"] for e in events))

    def test_actual_chezmoi_managed_respects_user_exclusions(self):
        (self.home / "chezmoi.toml").write_text('[data]\nseed = true\n')
        for user in ["0ta2", "guest"]:
            result = subprocess.run(
                [REAL_CHEZMOI, "--source=" + str(ROOT), "--destination=" + str(self.home),
                 "--config=" + str(self.home / "chezmoi.toml"),
                 "--override-data=" + json.dumps({"chezmoi": {"username": user}}),
                 "managed", "--path-style", "relative", "--include", "files,symlinks"],
                env=self.env, text=True, capture_output=True)
            self.assert_success(result)
            managed = set(result.stdout.splitlines())
            self.assertIn(".config/mise/config.toml", managed)
            self.assertIn(".agents/skills/dig/SKILL.md", managed)
            self.assertEqual(".claude/settings.json" in managed, user == "0ta2")
            self.assertEqual(".agents/skills/brainstorming/SKILL.md" in managed, user == "0ta2")
            self.assertEqual(".claude/skills/brainstorming" in managed, user == "0ta2")

    def test_actual_chezmoi_early_apply_only_mise(self):
        result = subprocess.run(
            [REAL_CHEZMOI, "--source=" + str(ROOT), "--destination=" + str(self.home),
                 "--config=" + str(self.home / "chezmoi.toml"), "apply", "--parent-dirs", "--",
             str(self.home / ".config/mise/config.toml")],
            env=self.env, text=True, capture_output=True)
        self.assert_success(result)
        self.assertEqual((self.home / ".config/mise/config.toml").read_text(),
                         (ROOT / "dot_config/mise/config.toml").read_text())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".agents").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
