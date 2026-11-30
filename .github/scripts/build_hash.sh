#!/usr/bin/env bash
# Print a hash of how the named ci.yml jobs build, for their cache keys: the
# jobs' definitions, the setup action they use, and standard input, where the
# caller passes anything else the build depends on.  It runs before the setup
# action, so it only uses tools every runner and container has.

set -euo pipefail

workflow=.github/workflows/ci.yml

input=$(
  for job in "$@"; do
    # A job runs from its "  name:" line to the next line at that indent.
    # Carriage returns are dropped so the job is found in a Windows checkout.
    awk -v job="  $job:" '
      { sub(/\r$/, "") }
      found && /^  [^ ]/ { exit }
      $0 == job { found = 1 }
      found { print }
      END { if (!found) exit 1 }
    ' "$workflow" || {
      echo "job $job not found in $workflow" >&2
      exit 1
    }
  done
  cat .github/actions/setup/action.yml
  cat
)

if command -v sha256sum > /dev/null; then
  hash=(sha256sum)
else
  hash=(shasum -a 256)
fi
printf '%s' "$input" | "${hash[@]}" | cut -d ' ' -f 1
