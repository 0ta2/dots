#!/usr/bin/env bash
# dots の宣言から user scope の不足分だけ導入する。settings は chezmoi cat の出力。
set -euo pipefail
settings=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

jq -r '.enabledPlugins // {} | to_entries[] | select(.value == true) | .key' "$settings" > "$work/desired"
test -s "$work/desired" || exit 0
claude plugin list --json > "$work/installed"
jq -e 'type == "array" and all(.[]; (.id | type == "string") and (.scope | type == "string"))' "$work/installed" >/dev/null

while IFS= read -r plugin; do
    if jq -e --arg id "$plugin" 'any(.[]; .id == $id and .scope == "user")' "$work/installed" >/dev/null; then
        continue
    fi
    marketplace=${plugin##*@}
    source=$(jq -r --arg name "$marketplace" '.extraKnownMarketplaces[$name].source | .repo // .url // .path // empty' "$settings")
    if [ -n "$source" ]; then
        claude plugin install "${plugin%@*}" --marketplace "$source" --scope user
    else
        claude plugin install "$plugin" --scope user
    fi
done < "$work/desired"
