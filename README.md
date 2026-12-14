# dots

## 初回の準備

macOS の Command Line Tools、GitHub の SSH 認証、Homebrew、chezmoi、mise を先に用意する。
Homebrew が未導入なら [公式手順](https://brew.sh/) に従って自分で導入する。

```bash
# Apple Silicon の例。Intel Mac は /usr/local/bin/brew を使う
eval "$(/opt/homebrew/bin/brew shellenv)"
brew install chezmoi mise
chezmoi init --source="$HOME/ghq/github.com/0ta2/dots" git@github.com:0ta2/dots.git
cd "$HOME/ghq/github.com/0ta2/dots"
mise trust
mise run sync
```

ユーザー名が `0ta2` のときはリポジトリの `Brewfile`、それ以外は `~/Brewfile` を使う。
後者は自分で用意してから実行する。`BREWFILE` の export や事前の全体 apply は不要。
Brewfile の App Store アプリには App Store のログイン、Claude プラグインには Claude の認証・
marketplace へのアクセスが必要。Codex のログインと任意の追加プラグイン導入は自分で行う。

## 日常のコマンド

```bash
cd ~/ghq/github.com/0ta2/dots
mise run sync
```

`sync` の手順は `mise.toml` の `tasks.sync.run` に記述している。
次の順で実行し、途中で失敗したらそこで止まる。

1. 必須コマンド、Brewfile、dots の未コミット変更を確認する。
2. `git pull --ff-only` で更新し、更新後の mise タスク定義で再開する。
3. chezmoi の管理対象に含まれる mise 設定だけを先行反映する。
4. Brewfile に列挙された対象を導入・更新する。
5. `mise install`、`mise upgrade --no-prune` で設定の範囲内を導入・更新する。固定バージョンは変更しない。
6. dots の管理対象スキルとリンクを反映し、外部スキルは宣言済みの `herdrdev/herdr` の `herdr` だけを同期する。
7. `chezmoi apply` で設定全体を反映する。
8. dots の Claude 設定が管理対象のユーザーだけ、有効な宣言のうち user scope に未導入のプラグインを導入する。
9. Codex の共通設定を既存設定にマージする。
10. 全工程の成功後だけ `mise prune --tools` で不要バージョンを整理する。

mise の遅延自動整理もこのリポジトリでは無効にし、整理を最後へ限定する。
Homebrew の強制整理、Brewfile 外の全件更新、gh 拡張・uv tool・skills の全件更新は行わない。
スキルや Claude 設定の選択は chezmoi の管理対象一覧に従い、ユーザー別の除外を維持する。
失敗原因を解消したら同じ `mise run sync` を再実行する。成功済み工程は再確認され、
導入済みの Claude プラグインを再導入しない。更新・設定反映は段階的で、失敗時の巻き戻しは行わない。

Claude の初回起動時の自動取得には依存せず、`sync` が不足分の導入完了まで待つ。
未登録 marketplace の追加と導入には Claude Code 2.1.292 以降の
[`plugin install --marketplace`](https://code.claude.com/docs/en/plugins/install#add-and-install-from-your-shell) を使う。

公開タスクは `sync`、`chezmoi:apply/add/template/diff/status`、
`security:sshd-harden` のみ。`chezmoi:apply` は設定反映だけを行い、
`security:sshd-harden` は引き続き sudo を伴う手動実行専用。

```bash
mise run chezmoi:diff
mise run chezmoi:status
mise run chezmoi:apply
```

直接実行するときもソースを指定する。

```bash
chezmoi --source="$HOME/ghq/github.com/0ta2/dots" apply
```

同期処理の検証は Python 3.8 以降・mise・chezmoi・jq がある環境で `python3 scripts/test-sync.py` を実行する。
HOME・XDG・mise の状態を一時ディレクトリへ隔離し、実ツールの導入・更新・整理はスタブへ置き換える。
mise 自体の動作は一時ディレクトリ内のダミーツールで確認する。

## mac セットアップ

- 一般
  - 情報 
    - `コンピュータ名` を変更
  - 自動入力とパスワード
    - `パスワードやパスキーを自動入力` をOFF
- アクセシビリティ
  - ポインタコントロール
    - トラックパッドオプション
      - `ドラッグにトラックパッドを使用` をON
- デスクトップとDock
  - `Dock` のサイズ小さく好みのサイズへ変更
  - `Dock` の拡大を好みの大きさへ変更
  - `Dock` を自動的に表示/非表示をOFF
  - 起動中のアプリケーションをアニメーションで表示をOFF
  - 起動済みのアプリケーションにインジケータを表示をOFF
  - アプリの提案と最近使用したアプリをDockに表示をOFF
- アプリの提案と最近使用したアプリをDockに表示をOFF
- 外観
  - `外観モード`をダークに変更
- キーボード
  - キーボードショートカット
    - `Spotlight検索を表示` のショートカットのチェックを外す
    - 入力ソース
      - 前の入力ソースを選択 を `Cmd + スペース` に変更
      - 入力メニューの次のソースを選択 を `Cmd + shift + スペース` に変更
    - 装飾キー
      - `CapsLock` を Ctrl に変更する
    - 入力ソース
      - USキー と ひらがな(Google)
- トラックパッド
  - ポイントとクリック
    - 軌跡の速さを一番早く
    - タップでクリック にチェック

## Neovim ローカル開発プラグインのリンク作成

`iwano.nvim` / `amanoukihashi.nvim` をローカルのリポジトリから読み込むため、下記のシンボリックリンクを作成する:

```bash
mkdir -p ~/.local/share/nvim/site/pack/mine/opt
ln -s ~/ghq/github.com/0ta2/iwano.nvim ~/.local/share/nvim/site/pack/mine/opt/iwano.nvim-local
ln -s ~/ghq/github.com/0ta2/amanoukihashi.nvim ~/.local/share/nvim/site/pack/mine/opt/amanoukihashi.nvim-local
```

