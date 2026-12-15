#!/bin/bash
# Developer check. Surface both Apple diagnostics even on a failed seal.
set -eu
app="${1:?application path required}"
log="$(mktemp)"
trap 'rm -f "$log"' EXIT
seal=0
/usr/bin/codesign --verify --deep --strict --verbose=4 "$app" || seal=$?
assessment=0
/usr/sbin/spctl --assess --type execute --verbose=4 "$app" >"$log" 2>&1 || assessment=$?
cat "$log"
printf '\ncodesign exit %s, spctl exit %s\n' "$seal" "$assessment"
if [ "$seal" -ne 0 ] || grep -Eiq 'has no resources|invalid signature|invalid resource|sealed resource|not signed at all|modified|damaged|missing or invalid|resource envelope' "$log"; then
  echo 'FAIL signature or resource integrity'
  exit 1
fi
if [ "$assessment" -eq 0 ]; then
  echo 'Assessment accepted on this host'
elif [ "$assessment" -eq 3 ] && grep -Eiq 'rejected|denied' "$log"; then
  echo 'Apple strict verification passed. Local policy rejected this ad hoc build.'
else
  echo 'Unexpected assessment result. Review the verbatim output above.'
  exit 1
fi
