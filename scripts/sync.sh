#!/usr/bin/env bash
# mise run sync の内部実装。pull 後は更新済みのタスク・スクリプトで再開する。
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

die() { echo "sync: $*" >&2; exit 1; }
for cmd in git chezmoi brew mise; do
    command -v "$cmd" >/dev/null || die "$cmd が必要です。README の初回準備を確認してください"
done

# BREWFILE の未設定・シェル起動前にも、dot_zshenv.tmpl と同じユーザー別の選択を使う。
brewfile=$(chezmoi --source="$root" execute-template '{{ if eq .chezmoi.username "0ta2" }}{{ joinPath .chezmoi.sourceDir "Brewfile" }}{{ else }}{{ joinPath .chezmoi.homeDir "Brewfile" }}{{ end }}')
test -f "$brewfile" || die "Brewfile がありません: $brewfile"
status=$(git status --porcelain)
test -z "$status" || die "dots に未コミットの変更があります"

case "${1-}" in
    '')
        git pull --ff-only
        # 古い mise タスクが保持する run 配列・環境で後続を実行しない。
        exec mise run sync -- --after-pull
        ;;
    --after-pull) ;;
    *) die "内部引数が不正です: $1" ;;
esac

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chezmoi --source="$root" managed --path-style relative --include files,symlinks > "$work/managed"

# 除外対象を引数で直接指定すると除外を迂回し得るため、managed の結果だけを使う。
config=()
skills=()
claude_settings=false
while IFS= read -r target; do
    case "$target" in
        .config/mise/*) config+=("$HOME/$target") ;;
        .agents/skills/*|.claude/skills/*) skills+=("$HOME/$target") ;;
        .claude/settings.json) claude_settings=true ;;
    esac
done < "$work/managed"
test "${#config[@]}" -gt 0 || die "chezmoi 管理対象の mise 設定がありません"
chezmoi --source="$root" apply --parent-dirs -- "${config[@]}"

# Brewfile 外の整理や Homebrew 全件更新はしない。自動 cleanup も抑止する。
env -u HOMEBREW_BUNDLE_INSTALL_CLEANUP -u HOMEBREW_BUNDLE_FORCE_INSTALL_CLEANUP \
    HOMEBREW_NO_INSTALL_CLEANUP=1 brew bundle install --upgrade --file="$brewfile"
mise install
mise upgrade --no-prune

# install/upgrade で入った uv・node 等の PATH を新しい mise 環境で解決する。
if [ "${#skills[@]}" -gt 0 ]; then
    chezmoi --source="$root" apply --parent-dirs -- "${skills[@]}"
fi
# 外部スキルは dots が宣言する herdr だけ。skills update による全件更新はしない。
mise exec -- npx --yes skills add herdrdev/herdr --skill herdr --global \
    --agent claude-code --agent codex --yes
chezmoi --source="$root" apply

if "$claude_settings"; then
    # 個人設定が除外されるユーザーでは、既存 ~/.claude/settings.json を読まない。
    chezmoi --source="$root" cat -- "$HOME/.claude/settings.json" > "$work/claude-settings.json"
    mise exec -- bash "$root/scripts/sync-claude-plugins.sh" "$work/claude-settings.json"
fi
mise exec -- "$root/scripts/codex-config-sync/sync.py"

# この行に到達するのは、上の全工程が成功したときだけ。
mise prune --tools
