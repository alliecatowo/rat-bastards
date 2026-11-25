#!/bin/sh
# Run from any working directory. Only the temporary test binary is generated.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
engine="$root/project/plugins/rat_bastards/engine"
out=$(mktemp -d "${TMPDIR:-/tmp}/rat-bastards-tests.XXXXXXXX")
trap 'rm -rf "$out"' EXIT HUP INT TERM
if [ "${1:-}" = "--route" ]; then
    "${CC:-cc}" -std=c11 -Wall -Wextra -Werror -O2 -I"$engine/include" \
        "$root/tests/match_route.c" "$engine/src/rb_sim.c" -o "$out/route"
    "$out/route"
    exit
fi
"${CC:-cc}" -std=c11 -Wall -Wextra -Werror -O2 -I"$engine/include" \
    "$root/tests/fixtures.c" "$engine/src/rb_sim.c" "$engine/src/rb_diagnostic.c" \
    "$engine/src/rb_control.c" -o "$out/fixtures"
"$out/fixtures" "$@"
