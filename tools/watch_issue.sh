#!/usr/bin/env bash
# SPDX-License-Identifier: MPL-2.0
# Keeps one GitHub issue, by its label, for a check that runs again and again: the nightly rehearsal of the weeks ahead
# (tools/rehearse.py; audit T17), the count of the weeks left (tools/weeks_left.py; audit O21) and the radio's error
# reports (tools/faults.py). The issue opens when the check finds something, and always holds its latest report. A comment,
# which emails the repository's watchers, is added only when the title changes, so finding again what the time before found
# sends nothing. Once the check finds nothing, a comment says so and the issue closes.
#
#   STATUS=... TITLE=... bash tools/watch_issue.sh LABEL "what the label means" dist/REPORT.md
#
# Needs gh and GH_TOKEN, and the check's STATUS (ok, or anything else) and TITLE.
set -euo pipefail
label=$1 about=$2 report=$3
if [ -n "${GITHUB_RUN_ID:-}" ]; then
  printf '\nThis check: %s/%s/actions/runs/%s\n' "$GITHUB_SERVER_URL" "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID" >> "$report"
fi
gh label create "$label" --color fbca04 --description "$about" >/dev/null 2>&1 || true
num=$(gh issue list --label "$label" --state open --limit 1 --json number --jq '.[0].number // empty')
if [ "$STATUS" != ok ]; then
  if [ -z "$num" ]; then
    gh issue create --title "$TITLE" --label "$label" --body-file "$report"
  else
    was=$(gh issue view "$num" --json title --jq .title)
    gh issue edit "$num" --title "$TITLE" --body-file "$report"
    if [ "$was" != "$TITLE" ]; then gh issue comment "$num" --body-file "$report"; fi
  fi
elif [ -n "$num" ]; then
  gh issue comment "$num" --body "$TITLE, so this issue is closing."
  gh issue close "$num"
else
  echo "$TITLE; no open issue to update."
fi
