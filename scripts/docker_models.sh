#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-check}" in
 check)
   sed -E 's|  .*/|  distribution/|' deploy/models.sha256 | (
      if command -v sha256sum >/dev/null; then sha256sum -c -
      else shasum -a 256 -c -; fi
   ) ;;
 install) python3 scripts/release_check.py --install ;;
 *) echo 'Choisir check ou install.' >&2; exit 2 ;;
esac
