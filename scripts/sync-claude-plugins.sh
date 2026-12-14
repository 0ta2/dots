#!/usr/bin/env bash
set -euo pipefail

jq -r '. as $settings | .enabledPlugins | to_entries[] | select(.value == true) |
    (.key | split("@")) as $id |
    [$id[0], $settings.extraKnownMarketplaces[$id[1]].source.repo] | @tsv' "$1" |
while IFS=$'\t' read -r plugin source; do
    claude plugin install "$plugin" --marketplace "$source" --scope user
done
