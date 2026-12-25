# CLAUDE.md

このファイルはリポジトリで作業する際に Claude Code (claude.ai/code) へのガイダンスを提供します。

## 概要

[chezmoi](https://www.chezmoi.io/) で管理するドットファイルリポジトリです。chezmoi の命名規則に従ってファイルが `$HOME` へデプロイされます。

mise の dotfiles 管理へ1つずつ移行中です。移行済みのファイルは `dotfiles/` に置き、`mise.toml` の `[dotfiles]` に
書いたとおりにシンボリックリンクで配ります。1つのファイルを chezmoi と mise の両方で管理しないこと。

## よく使うコマンド

`mise.toml` で公開しているタスクは次のとおりです。

```bash
mise run sync                  # 取得・導入・更新・設定反映・不要なmiseバージョンの整理
```

### chezmoi

```bash
mise run chezmoi:apply          # ドットファイルの反映
mise run chezmoi:diff           # 差分確認
mise run chezmoi:status         # 管理状態の確認
mise run chezmoi:add            # ファイルを管理下へ追加
mise run chezmoi:template       # テンプレート化
```

### mise の dotfiles

```bash
mise dot status --verbose       # リンクの状態の確認
mise dot apply                  # リンクの作成（sync からも実行）
```

リポジトリの中で実行する（外では `[dotfiles]` が読まれない）。リンク先はリポジトリのファイルなので、
どちらを編集しても同じで、取り込みの作業は要らない。リンクの場所に実物のファイルがあると止まるので、
中身を確かめてから `mise dot apply --force <path>` で置き換える（元のファイルは mise がバックアップに移す）。

### SSH設定

```bash
mise run security:sshd-harden   # sudo 必要、手動実行のみ
```

直接 chezmoi コマンドを実行する場合は `--source` を指定する:
```bash
chezmoi --source=~/ghq/github.com/0ta2/dots apply
```

**罠**: `--source` を付けずに `chezmoi apply/diff/managed` を叩くと、デフォルトソース
(`~/.local/share/chezmoi`、ほぼ空スタブ) を見てしまい「managed でない」と誤判定する。

`~/.config/` 配下のファイルを編集する前に、必ず一度 chezmoi 管理下か確認する:
```bash
chezmoi --source=~/ghq/github.com/0ta2/dots managed | grep <name>
```
`find dots -iname '*<name>*'` で済ませない(該当ファイルを見落として直接編集し、次の
`chezmoi apply` で上書きされる事故が過去に複数回発生している)。実体を直接編集して
しまった場合は `mise run chezmoi:add <path>` でソース側に取り込む。

Lua ファイル（Neovim設定）のLint:
```bash
selene dot_config/nvim/
```

## Claude Code mods

- `dot_claude/mods/` の mod を変えた PR は、出す前に `bash scripts/mods-check.sh` を通す。`claude plugin test` /
  `validate` は型を見ないので、`tsc --noEmit` まで回す (`kind === 'directory'` のような型の食い違いが test を素通りした)
- tsc の型定義はセッションが mod を読み込んだときに `~/.claude/mods/<mod>/.claude-plugin/types/` へ生成され、リポジトリには無い。
  まだ読み込まれていない mod は、読み込み済みの別の mod の型定義を借りて回す (MCP の一覧以外は mod 間で同じ)
- 新しい mod を足したら `dot_claude/settings.json` の `CLAUDE_CODE_PLUGIN_DIRS` にも足す (足さないと読み込まれない)

## chezmoi のファイル命名規則
- `dot_` prefix → デプロイ時に `.` prefix になる（例: `dot_config/` → `~/.config/`）
- `private_` prefix → パーミッション600でデプロイ
- `executable_` prefix → 実行可能ファイルとしてデプロイ
- `.tmpl` suffix → Go テンプレートとして処理される

`run_once_`/`run_onchange_` (chezmoi apply に自動フックするスクリプト) は現在未使用。
ネットワークを伴う導入・更新は `mise run sync`、sudo を伴う sshd 設定は
`mise run security:sshd-harden` の明示タスクとして持つ。

## アーキテクチャ

### ディレクトリ構成

```
dots/
├── .chezmoiexternal.toml     # 外部 git リポジトリ（tmux プラグイン）
├── .chezmoiignore            # chezmoi でデプロイしないファイル（Brewfile, mise.toml, scripts/, dotfiles/等）
├── dot_agents/skills/        # → ~/.agents/skills/ (Claude Code / Codex 共通 skill の正本)
├── dot_claude/               # → ~/.claude/ (Claude Code 設定と共通 skill へのリンク)
├── dot_codex/rules/          # → ~/.codex/rules/ (Codex execpolicy の許可コマンド定義)
│   └── personal.rules            # Claude の permissions.allow を安全な prefix 単位で移植
├── dot_config/               # → ~/.config/
│   ├── nvim/                 # Neovim設定（lazy.nvim, selene でLint）
│   ├── zsh/                  # zsh設定（zimfw使用）
│   ├── zed/                  # Zed エディタ設定
│   ├── tmux/                 # tmux設定
│   ├── git/                  # Git設定
│   ├── mise/                 # mise設定
│   ├── ghostty/              # Ghostty ターミナル設定
│   ├── lazygit/              # lazygit設定
│   ├── karabiner/            # Karabiner-Elements設定
│   └── zsh-abbr/             # zsh 略語設定
├── dotfiles/                 # mise がリンクで配る設定ファイル（chezmoi管理外）
│   └── starship.toml             # → ~/.config/starship.toml
├── dot_local/bin/            # → ~/.local/bin/ （カスタムスクリプト）
│   ├── executable_ta                    # カスタムスクリプト
│   ├── executable_herdr-scheduler       # ~/.config/herdr/scheduler/*.md を launchd に登録し herdr 上の claude で実行
│   └── executable_dots-sshd-harden.tmpl # sshd hardening (mise run security:sshd-harden から手動実行)
├── scripts/codex-config-sync/  # chezmoi 配布対象外 (.chezmoiignore)。mise run sync から呼ぶ
│   ├── sync.py                     # managed.toml を ~/.codex/config.toml へ tomlkit でマージ
│   └── managed.toml                 # dots が宣言する Codex 共通設定 (未知キー/Desktop stateは触らない)
├── Brewfile                  # Homebrew パッケージ定義（chezmoi管理外）
├── mise.toml                 # mise タスクとリンクの定義（chezmoi管理外）
└── selene.toml               # Lua linter 設定（neovim標準, global_usage/unused_variable=deny）
```

### テンプレート変数

`.tmpl` ファイルでは chezmoi テンプレート変数が使える:
- `.chezmoi.username` → ユーザー名。`"0ta2"` の場合はプライベート設定（Brewfile をリポジトリ内から参照）、それ以外は `~/Brewfile`
- `.claudeAllowDomains` → Claude Code の curl 許可ドメイン一覧（`dot_claude/settings.json.tmpl`）

### Claude Code 設定（`dot_claude/settings.json.tmpl`）

- 言語: 日本語
- Vim モード: 有効
- ステータスライン: モデル名とコンテキスト使用率を表示（`statusline-command.sh`）
- 通知: Stop/Notification フックで `terminal-notifier` を使って macOS 通知
- パーミッション: `rm -rf` と `sudo` は deny、`git push/merge/rebase` は確認必須

### Codex 設定（`dot_codex/rules/personal.rules`, `scripts/codex-config-sync/`）

- `dot_codex/rules/personal.rules` は `dot_claude/settings.json` の `permissions.allow` を
  Codex execpolicy の `prefix_rule` へ安全な prefix 単位で移植したもの。`rtk:*`、
  引数の部分一致が必要なもの (`curl:http://localhost*`)、動詞を任意に変えられるもの
  (`gh api` の `--method`) は execpolicy で安全に絞り込めないため移植しない。
  `git branch` や `herdr` の各名前空間のように削除・送信系のサブコマンドが混在するものは、
  閲覧・状態確認系のサブコマンドだけを個別に列挙する (一括 allow しない)。
  ファイル読み取りの deny は execpolicy の対象外。
- `scripts/codex-config-sync/sync.py` は chezmoi 配布対象外 (`.chezmoiignore`)。
  `managed.toml` に列挙したキーだけを tomlkit で `~/.codex/config.toml` へマージし、
  `projects`/`notice`/`tui`/`marketplaces` などの Codex Desktop/CLI が書く state と
  未知キーには触れない。`mise run sync` から呼ぶ。

### 共通 skills

全リポジトリで使う skill の正本は `dot_agents/skills/` に置く。
chezmoi は `~/.agents/skills/` へ配布し、`dot_claude/skills/symlink_*` により
`~/.claude/skills/` からも同じ実体を参照する。内容を2箇所へコピーしない。

`~/.agents/skills/` は Claude Code と Codex の両方が読む。frontmatter は
両者が解釈できるフィールドだけを使う。`name` / `description` / `allowed-tools` /
`disable-model-invocation` / `user-invocable` は両対応。**`when_to_use` は使わない**
(Codex 側に実装が無く、書いてもトリガー情報が Codex から見えなくなる)。
発動条件・トリガー語句・除外条件はすべて `description` に書く。Claude Code は
`description` と `when_to_use` を連結して一覧に載せるため、まとめても損失はない。

### Neovim 設定（`dot_config/nvim/`）

lazy.nvim でプラグイン管理。プラグインは `lua/plugins/` に機能ごとに分割:
- `ai.lua` - AI 補完系
- `coding.lua` - コーディング支援
- `lsp.lua` - LSP設定
- `picker.lua` - ファイル選択
- `ui.lua` - UI系
- 等

`lua/lazy-plugins.lua.tmpl` はテンプレートファイルで、プラグインリストを管理。
