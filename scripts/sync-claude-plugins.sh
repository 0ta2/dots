#!/usr/bin/env bash
# chezmoi apply 後、dots の有効な宣言のうち user scope で未導入のものだけを導入する。
set -euo pipefail
settings=$1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

jq -r '.enabledPlugins // {} | to_entries[] | select(.value == true) | .key' "$settings" > "$work/desired"
test -s "$work/desired" || exit 0
claude plugin list --json > "$work/installed"
jq -e 'type == "array" and all(.[]; (.id | type == "string") and (.scope | type == "string"))' "$work/installed" >/dev/null
read_marketplaces() {
    claude plugin marketplace list --json > "$work/marketplaces"
    jq -e 'type == "array" and all(.[]; .name | type == "string")' "$work/marketplaces" >/dev/null
}
read_marketplaces

while IFS= read -r plugin; do
    if jq -e --arg id "$plugin" 'any(.[]; .id == $id and .scope == "user")' "$work/installed" >/dev/null; then
        continue
    fi
    marketplace=${plugin##*@}
    if ! jq -e --arg name "$marketplace" 'any(.[]; .name == $name)' "$work/marketplaces" >/dev/null; then
        # 標準 marketplace は CLI の既定に任せ、追加宣言の GitHub source だけを登録する。
        repo=$(jq -r --arg name "$marketplace" '.extraKnownMarketplaces[$name].source | select(.source == "github") | .repo // empty' "$settings")
        if [ -n "$repo" ]; then
            claude plugin marketplace add "$repo"
            read_marketplaces
        fi
    fi
    claude plugin install "$plugin" --scope user
done < "$work/desired"
