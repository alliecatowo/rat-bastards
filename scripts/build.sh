#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
cli=${GB_STUDIO_CLI:-}
if [ -z "$cli" ] && ! command -v gb-studio-cli >/dev/null 2>&1; then
  cli="$HOME/Library/Application Support/modretro-chromatic/toolchain/.local/vendor/gb-studio/out/cli/gb-studio-cli.js"
fi
run_cli() {
  if [ -n "$cli" ]; then
    node "$cli" "$@"
  else
    gb-studio-cli "$@"
  fi
}
if [ -n "$cli" ] && [ ! -f "$cli" ]; then
  echo 'Install GB Studio 4.3.2 and set GB_STUDIO_CLI to out/cli/gb-studio-cli.js.' >&2
  exit 1
fi
version=$(run_cli --version)
if [ "$version" != "4.3.2" ]; then
  echo "The release uses GB Studio 4.3.2. The selected CLI reports $version." >&2
  exit 1
fi

# GB Studio uses a fixed _gbsbuild directory under the OS temporary path.
# A private parent prevents one invocation from deleting another's build.
work=$(mktemp -d "${TMPDIR:-/tmp}/rat-bastards.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export TMPDIR="$work"
run_cli make:rom project/project.gbsproj "$work/linked.gbc"

mkdir -p project/build dist
node scripts/finalize-rom.mjs "$work/linked.gbc" "$work/_gbsbuild" dist/rat_bastards.gbc
cp dist/rat_bastards.gbc project/build/rat_bastards.gbc
cp "$work/_gbsbuild/build/rom/rat_bastards.noi" project/build/rat_bastards.noi
