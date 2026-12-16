#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd "$(dirname "$0")/.." && pwd)
# .chezmoiignore と同じ端末分岐を使い、設定の読み取りやツール起動より先に判定する。
personal=$(chezmoi --source="$source_dir" execute-template '{{ eq .chezmoi.username "0ta2" }}')
if [[ "$personal" != true ]]; then
    echo "agent-settings-sync: skipped (local settings)"
    exit 0
fi

mise exec -- bash "$source_dir/scripts/sync-claude-plugins.sh" "$source_dir/dot_claude/settings.json"
mise exec -- "$source_dir/scripts/codex-config-sync/sync.py"
