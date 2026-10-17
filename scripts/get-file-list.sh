#!/bin/bash

cd ~/dev/avalon/scripts

echo "Paste file list (finish with an empty line / Enter):"

lines=()
while IFS= read -r line; do

# Bricht ab, wenn die eingegebene Zeile leer ist

[[ -z "$line" ]] && break
lines+=("$line")
done

# Verwandelt das Array in eine komma-separierte Liste

file_list=$(IFS=,; echo "${lines[*]}")

code2prompt ~/dev/avalon --include="$file_list" -F markdown --output-file=../data/exchange-files

