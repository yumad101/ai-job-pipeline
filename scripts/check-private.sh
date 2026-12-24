#!/usr/bin/env bash
# Local-only privacy gate. Greps this repo (every tracked or not-yet-ignored file, every file name, and the full
# git history) for the literal private values listed in ~/.config/portfolio/forbidden.txt.
# That file stays on the owner's machine and is never committed. This script prints only counts and line
# numbers of the forbidden file, never a value. Exit 0 = clean, 1 = a hit, 2 = setup problem.
set -euo pipefail

FORBIDDEN="${FORBIDDEN_FILE:-$HOME/.config/portfolio/forbidden.txt}"
if [ ! -f "$FORBIDDEN" ]; then
  echo "check-private: forbidden list not found at $FORBIDDEN" >&2
  echo "Create it (one private literal per line, chmod 600, never commit it) and run again." >&2
  exit 2
fi

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git ls-files -z --cached --others --exclude-standard > "$TMP/files"
tr '\0' '\n' < "$TMP/files" > "$TMP/names"
git log -p --all --full-history --format=fuller > "$TMP/history" 2>/dev/null || true

nfiles=$(tr -cd '\0' < "$TMP/files" | wc -c | tr -d ' ')
total=0
lineno=0
values=0
while IFS= read -r value || [ -n "$value" ]; do
  lineno=$((lineno + 1))
  value="${value%$'\r'}"
  [ -z "$value" ] && continue
  values=$((values + 1))
  in_files=$( (xargs -0 grep -a -F -i -l -s -e "$value" -- < "$TMP/files" || true) | wc -l | tr -d ' ')
  in_names=$( (grep -a -F -i -c -e "$value" "$TMP/names" || true) | tr -d ' ')
  in_hist=$( (grep -a -F -i -c -e "$value" "$TMP/history" || true) | tr -d ' ')
  if [ "$in_files" != "0" ] || [ "$in_names" != "0" ] || [ "$in_hist" != "0" ]; then
    echo "HIT forbidden line $lineno: $in_files file(s), $in_names file name(s), $in_hist history line(s)"
    total=$((total + 1))
  fi
done < "$FORBIDDEN"

if [ "$total" -gt 0 ]; then
  echo "check-private: FAIL, $total of $values forbidden values found (scanned $nfiles files + git history)"
  exit 1
fi
echo "check-private: OK, 0 of $values forbidden values found (scanned $nfiles files + git history)"
