#!/usr/bin/env bash
# AQEF gate for one pull request (Level 2 in docs/core.md). Any CI system can call it.
#
# It runs the Test Guard and the red-before-green check on the pull request, and then, for each
# spec folder that the pull request changes (specs/<feature>/), the Traceability Bot, the metrics
# assembler and the Quality Gatekeeper.
#
# Usage: bots/pr-gate.sh <base-ref> <results.xml>...
#   <results.xml>  JUnit XML of the test run of this pull request. Without it, new_product_defects
#                  is missing and the gate fails closed.
# Environment (defaults in brackets):
#   AQEF_TESTS         test folders, separated by spaces [tests]
#   AQEF_EXTRA_DIR     JSON files with optional metrics from your own tools [aqef-out/extra]
#                      For an AI feature, put the eval results here: {"eval": {...}}
#   AQEF_OUT           output folder [aqef-out]
#   AQEF_CONFIG [.aqef/config.yaml]  AQEF_SPECS [specs]  AQEF_CAPABILITIES [domain/capabilities]  PYTHON [python3]
#
# Writes $AQEF_OUT/decision, $AQEF_OUT/summary.md and $AQEF_OUT/results.jsonl (normalized results
# for triage; they do not change the decision). When the pull request changes several specs,
# the worst decision wins. A pull request that changes no spec gets NO_SPEC: only the Test Guard runs.
# Exit codes: 0 PASS, FOLLOW_UP or NO_SPEC; 1 FAIL; 2 ESCALATE; 3 ERROR.
set -uo pipefail

base=${1:?usage: pr-gate.sh <base-ref> <results.xml>...}
shift
bots=$(cd "$(dirname "$0")" && pwd)
py=${PYTHON:-python3}
out=${AQEF_OUT:-aqef-out}
config=${AQEF_CONFIG:-.aqef/config.yaml}
specs=${AQEF_SPECS:-specs}
specs=${specs%/}
caps=${AQEF_CAPABILITIES:-domain/capabilities}
read -r -a tests <<< "${AQEF_TESTS:-tests}"
mkdir -p "$out"
summary="$out/summary.md"
: > "$summary"
final=NO_SPEC

rank() { case $1 in NO_SPEC|PASS) echo 0 ;; FOLLOW_UP) echo 1 ;; ESCALATE) echo 2 ;; FAIL) echo 3 ;; *) echo 4 ;; esac; }
worst() { if [ "$(rank "$1")" -gt "$(rank "$final")" ]; then final=$1; fi; }
say() { printf '%s\n' "$*" | tee -a "$summary"; }
run() { "$@" 2>&1 | tee -a "$summary"; return "${PIPESTATUS[0]}"; }

say '```'
run "$py" "$bots/testguard.py" --base "$base" --config "$config"
code=$?
[ "$code" -le 1 ] || worst ERROR
"$py" "$bots/testguard.py" --base "$base" --config "$config" --json > "$out/testguard.json"

if [ $# -gt 0 ]; then
  run "$py" "$bots/normalize.py" --results "$@" --tests "${tests[@]}" --capabilities "$caps" \
    --config "$config" --out "$out/results.jsonl"
fi

features=$(git diff --name-only "$base...HEAD" -- "$specs/" | sed -nE "s#^$specs/([^/]+)/.*#\1#p" | sort -u)
if [ -z "$features" ]; then
  say "No spec folder changed in this pull request: only the Test Guard runs."
  [ "$code" -eq 0 ] || worst FAIL
else
  red=()
  for f in $features; do
    for x in "$specs/$f"/runs/*red*.xml; do [ -e "$x" ] && red+=("$x"); done
  done
  extra=()
  for x in "${AQEF_EXTRA_DIR:-$out/extra}"/*.json; do [ -e "$x" ] && extra+=("$x"); done

  run "$py" "$bots/redgreen.py" --base "$base" --config "$config" --red ${red[@]+"${red[@]}"}
  [ $? -le 1 ] || worst ERROR
  "$py" "$bots/redgreen.py" --base "$base" --config "$config" --red ${red[@]+"${red[@]}"} --json > "$out/redgreen.json"

  for f in $features; do
    say ""
    if [ ! -f "$specs/$f/spec.md" ]; then say "$f: no spec.md"; worst ERROR; continue; fi
    run "$py" "$bots/traceability.py" --spec "$specs/$f/spec.md" --tests "${tests[@]}" --config "$config"
    rc=$?
    if [ "$rc" -eq 1 ]; then worst FAIL; elif [ "$rc" -gt 1 ]; then worst ERROR; continue; fi
    "$py" "$bots/traceability.py" --spec "$specs/$f/spec.md" --tests "${tests[@]}" --config "$config" --json > "$out/$f-trace.json"
    run "$py" "$bots/metrics.py" --trace "$out/$f-trace.json" --redgreen "$out/redgreen.json" \
      --testguard "$out/testguard.json" --capabilities "$caps" --results "$@" \
      --extra ${extra[@]+"${extra[@]}"} --out "$out/$f-metrics.json" || { worst ERROR; continue; }
    "$py" "$bots/gatekeeper.py" --config "$config" --metrics "$out/$f-metrics.json" > "$out/$f-gate.txt" 2>&1
    rc=$?
    tee -a "$summary" < "$out/$f-gate.txt"
    case $rc in
      0) if grep -q "^AQEF gate: FOLLOW_UP" "$out/$f-gate.txt"; then worst FOLLOW_UP; else worst PASS; fi ;;
      1) worst FAIL ;;
      2) worst ESCALATE ;;
      *) worst ERROR ;;
    esac
  done
fi
say '```'
say "AQEF decision: $final"
echo "$final" > "$out/decision"
case $final in FAIL) exit 1 ;; ESCALATE) exit 2 ;; ERROR) exit 3 ;; *) exit 0 ;; esac
