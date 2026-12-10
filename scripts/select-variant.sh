#!/usr/bin/env bash
# Turns the tagged cv.yaml into a plain RenderCV file for one variant.
# Usage: VARIANT=ai-systems bash scripts/select-variant.sh cv.yaml > rendered.yaml
set -euo pipefail
: "${VARIANT:?VARIANT is required}"

# Fail clearly on a typo'd variant name instead of rendering an empty summary
yq -e '.variants[strenv(VARIANT)]' "$1" > /dev/null \
  || { echo "Unknown variant: $VARIANT" >&2; exit 1; }

yq '
  .cv.sections.summary = [.variants[strenv(VARIANT)].summary]
  | .cv.sections.experience[].highlights |= map(
      select(tag == "!!str" or (.only | any_c(. == strenv(VARIANT))))
      | (select(tag == "!!str") // .text)
    )
  | del(.variants)
' "$1"
