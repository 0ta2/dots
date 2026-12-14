# dots

## 初回の準備

macOS の Command Line Tools、GitHub の SSH 認証、Homebrew、chezmoi、mise を先に用意する。
Homebrew が未導入なら [公式手順](https://brew.sh/) に従って自分で導入する。

```bash
eval "$(/opt/homebrew/bin/brew shellenv)"
brew install chezmoi mise
chezmoi init --source="$HOME/ghq/github.com/0ta2/dots" git@github.com:0ta2/dots.git
cd "$HOME/ghq/github.com/0ta2/dots"
mise trust
mise run sync
```

リポジトリの `Brewfile` を使う。`BREWFILE` の export や事前の全体 apply は不要。
Brewfile の App Store アプリには App Store のログイン、Claude プラグインには Claude Code 2.1.292 以降、Claude の認証・
marketplace へのアクセスが必要。Codex のログインと任意の追加プラグイン導入は自分で行う。

## 日常のコマンド

```bash
cd ~/ghq/github.com/0ta2/dots
mise run sync
```

`sync` の実行順は [`mise.toml`](mise.toml) の `tasks.sync.run` に定義している。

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

