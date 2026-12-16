#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["tomlkit"]
# ///
"""一時 HOME で sync を検証する。git/brew/mise/claude はテスト用 CLI に置き換える。"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parent.parent
EDITOR = "Library/Application Support/Code/User/settings.json"


class AgentSettingsSyncTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dots-agent-sync-")
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.home = base / "home"
        self.home.mkdir()
        self.source = base / "source with spaces"
        shutil.copytree(ROOT, self.source, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        # 外部リポジトリ取得だけを除外し、実際の ignore・symlink・テンプレートを適用する。
        (self.source / ".chezmoiexternal.toml").unlink()
        self.bin = base / "bin"
        self.bin.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_CACHE_HOME": str(base / "cache"),
            "XDG_DATA_HOME": str(base / "data"),
            "XDG_STATE_HOME": str(base / "state"),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "BREWFILE": str(self.home / "Brewfile"),
            "TEST_PYTHON": sys.executable,
        }
        for name in ("git", "brew", "mise", "claude"):
            cli = self.bin / name
            cli.write_text(
                f"#!{sys.executable}\n"
                "import os, pathlib, subprocess, sys\n"
                "home = pathlib.Path.home()\n"
                "name = pathlib.Path(sys.argv[0]).name\n"
                "with (home / 'calls').open('a') as log:\n"
                "    log.write(name + ' ' + ' '.join(sys.argv[1:]) + '\\n')\n"
                "if name == 'mise' and sys.argv[1:3] == ['exec', '--']:\n"
                "    cmd = sys.argv[3:]\n"
                "    if cmd[0].endswith('.py'):\n"
                "        cmd.insert(0, os.environ['TEST_PYTHON'])\n"
                "    sys.exit(subprocess.call(cmd))\n"
                "if name == 'claude':\n"
                "    dest = home / '.claude/plugins/test-installed.txt'\n"
                "    dest.parent.mkdir(parents=True, exist_ok=True)\n"
                "    with dest.open('a') as installed:\n"
                "        installed.write(' '.join(sys.argv[1:]) + '\\n')\n"
            )
            cli.chmod(0o755)

    def write(self, relative, text):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def identity(self, username):
        self.write(".config/chezmoi/chezmoi.toml", f'[data.chezmoi]\nusername = "{username}"\n')

    def run_cli(self, *args):
        result = subprocess.run(args, cwd=self.source, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def sync(self):
        tasks = tomllib.loads((self.source / "mise.toml").read_text())
        # mise 自体の起動・導入なしで、通常 sync に定義されたコマンドを順番どおり実行する。
        for command in tasks["tasks"]["sync"]["run"]:
            self.run_cli("bash", "-eu", "-c", command.replace("{{vars.source}}", str(self.source)))

    def snapshot(self):
        result = {}
        for relative in (".claude", ".codex", ".copilot", EDITOR, ".config/mise/config.toml",
                         ".agents/skills/commit", ".config/herdr/scheduler"):
            root = self.home / relative
            paths = [root, *root.rglob("*")] if root.is_dir() else [root]
            for path in paths:
                key = str(path.relative_to(self.home))
                if path.is_symlink():
                    result[key] = ("link", os.readlink(path))
                elif path.is_file():
                    result[key] = ("file", path.read_bytes(), path.stat().st_mode)
        return result

    def test_local_settings_survive_sync_and_identity_change(self):
        # 一度配布したファイルにも ignore が効き、削除・書き換えないことを検証する。
        self.identity("0ta2")
        self.run_cli("chezmoi", f"--source={self.source}", "apply", "--force")
        self.identity("local-user")
        self.write(".claude/settings.json", '{"enabledPlugins":{"local@example":true}}\n')
        self.write(".claude/CLAUDE.md", "local instructions\n")
        self.write(".claude/mods/accent/hooks/register.tsx", "local mod\n")
        self.write(".claude/local-skill/SKILL.md", "local skill\n")
        link = self.home / ".claude/skills/dig"
        link.unlink()
        link.symlink_to("../local-skill")
        self.write(".codex/config.toml", '# local\nmodel = "local-model"\n')
        self.write(".codex/rules/personal.rules", "local rules\n")
        self.write(".copilot/settings.json", '{"theme":"local"}\n')
        self.write(EDITOR, '{"github.copilot.nextEditSuggestions.enabled":false}\n')
        self.write(".config/mise/config.toml", "# local tools\n")
        self.write(".agents/skills/commit/SKILL.md", "local shared skill\n")
        self.write(".config/herdr/scheduler/local.md", "local schedule\n")
        before = self.snapshot()
        self.sync()
        self.sync()
        self.assertEqual(before, self.snapshot())
        calls = (self.home / "calls").read_text()
        self.assertNotIn("mise exec", calls)
        self.assertNotIn("claude ", calls)
        managed = self.run_cli("chezmoi", f"--source={self.source}", "managed").splitlines()
        self.assertFalse(any(p.startswith((".claude", ".codex", ".copilot")) for p in managed))
        self.assertNotIn(EDITOR, managed)

    def test_local_empty_home_does_not_receive_agent_settings(self):
        self.identity("local-user")
        self.sync()
        self.assertEqual({}, self.snapshot())

    def test_personal_sync_applies_plugins_and_merges_codex(self):
        self.identity("0ta2")
        self.write(".codex/config.toml", '# keep comment\nmodel = "old"\nunknown = "keep"\n'
                   '\n[projects."/fictional"]\ntrust_level = "trusted"\n')
        self.sync()
        self.assertEqual(json.loads((self.source / "dot_claude/settings.json").read_text()),
                         json.loads((self.home / ".claude/settings.json").read_text()))
        self.assertTrue((self.home / ".claude/skills/dig").is_symlink())
        self.assertTrue((self.home / ".claude/skills/dig/SKILL.md").is_file())
        self.assertEqual((self.source / "private_dot_copilot/private_settings.json").read_bytes(),
                         (self.home / ".copilot/settings.json").read_bytes())
        self.assertEqual((self.source / "private_Library/private_Application Support/private_Code/User/settings.json").read_bytes(),
                         (self.home / EDITOR).read_bytes())
        installed = (self.home / ".claude/plugins/test-installed.txt").read_text().splitlines()
        settings = json.loads((self.source / "dot_claude/settings.json").read_text())
        expected = []
        for key, enabled in settings["enabledPlugins"].items():
            if enabled is True:
                plugin, marketplace = key.split("@")
                repo = settings["extraKnownMarketplaces"][marketplace]["source"]["repo"]
                expected.append(f"plugin install {plugin} --marketplace {repo} --scope user")
        self.assertEqual(expected, installed)
        config = self.home / ".codex/config.toml"
        merged = tomllib.loads(config.read_text())
        for key, value in tomllib.loads((self.source / "scripts/codex-config-sync/managed.toml").read_text()).items():
            self.assertEqual(value, merged[key])
        self.assertEqual("keep", merged["unknown"])
        self.assertEqual({"/fictional": {"trust_level": "trusted"}}, merged["projects"])
        self.assertIn("# keep comment", config.read_text())
        before = config.read_bytes()
        self.sync()
        self.assertEqual(before, config.read_bytes())

    def test_identity_failure_stops_before_tool_start(self):
        cli = self.bin / "chezmoi"
        cli.write_text("#!/bin/sh\nexit 23\n")
        cli.chmod(0o755)
        result = subprocess.run(["bash", str(self.source / "scripts/sync-agent-settings.sh")], env=self.env)
        self.assertEqual(23, result.returncode)
        self.assertFalse((self.home / "calls").exists())


if __name__ == "__main__":
    unittest.main()
