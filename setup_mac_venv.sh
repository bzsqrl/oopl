#!/bin/sh
# Creates venv-universal, the build environment for the universal Mac app.
#   sh setup_mac_venv.sh
# Needs the python.org Python (universal2) installed - see BUILD_INSTRUCTIONS.md.
# Homebrew's Python can't be used: it's built for one CPU type only.
# Versions are pinned so builds are repeatable; Pillow has no universal2 wheel,
# so its Apple silicon and Intel wheels are merged into one with delocate.
set -eu
PYTHON_VERSION=3.15
PILLOW=13.0.0
repo=$(cd "$(dirname "$0")" && pwd)
py=/Library/Frameworks/Python.framework/Versions/$PYTHON_VERSION/bin/python$PYTHON_VERSION
[ -x "$py" ] || { echo "Missing $py - install Python $PYTHON_VERSION from python.org (see BUILD_INSTRUCTIONS.md)" >&2; exit 1; }

venv="$repo/venv-universal"
rm -rf "$venv"
"$py" -m venv "$venv"
pip="$venv/bin/python -m pip"
$pip install -q --upgrade pip

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$py" -m venv "$work/tools"
"$work/tools/bin/python" -m pip install -q delocate
pyver=$("$py" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
for platform in macosx_11_0_arm64 macosx_10_15_x86_64; do
	$pip download -q --no-deps --only-binary=:all: --python-version "$pyver" \
		--platform "$platform" -d "$work/wheels" "pillow==$PILLOW"
done
"$work/tools/bin/delocate-merge" "$work"/wheels/*.whl -w "$work/merged" >/dev/null
$pip install -q "$work"/merged/*universal2.whl -r "$repo/requirements-mac.txt"
echo "$venv ready:"
$pip list --format=freeze
