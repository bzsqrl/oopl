#!/bin/sh
# Builds a signed, notarized, universal (Apple silicon + Intel) Oopl.app and
# packages it for release as
# Oopl-v<version>-macOS.zip (an Oopl folder with the app, LICENSE and
# FFMPEG-LICENSE.txt).
#   sh mac_release.sh
# Run from anywhere; uses venv-universal (or $OOPL_PYTHON), which must be the
# python.org universal2 Python (see BUILD_INSTRUCTIONS.md), and libs/ffmpeg,
# libs/ffprobe. Builds libs/tkdnd with build_tkdnd_mac.sh if it's missing.
# Signing uses the keychain's Developer ID Application certificate
# (OOPL_SIGN_IDENTITY picks one if there are several), so no name or team ID is
# kept in the repository. Notarizing uses the keychain profile made by
# `xcrun notarytool store-credentials` (whorld-notary unless OOPL_NOTARY_PROFILE
# says otherwise). OOPL_NOTARIZE=0 signs without notarizing.
set -eu
repo=$(cd "$(dirname "$0")" && pwd)
cd "$repo"
python=${OOPL_PYTHON:-$repo/venv-universal/bin/python}
export OOPL_PYTHON="$python"
case "$(lipo -archs "$("$python" -c 'import sys; print(sys.executable)')")" in
	*x86_64*arm64*|*arm64*x86_64*) ;;
	*) echo "$python is not a universal Python - see BUILD_INSTRUCTIONS.md" >&2; exit 1;;
esac
[ -d libs/tkdnd/osx-arm64-tcl9 ] && [ -d libs/tkdnd/osx-x64-tcl9 ] || sh build_tkdnd_mac.sh

# FFmpeg must have the HAP encoder (see CLAUDE.md)
./libs/ffmpeg -hide_banner -encoders 2>/dev/null | grep -qE ' hap ' ||
	{ echo "libs/ffmpeg has no HAP encoder - see BUILD_INSTRUCTIONS.md" >&2; exit 1; }

identity=${OOPL_SIGN_IDENTITY:-$(security find-identity -v -p codesigning |
	sed -n 's/.*"\(Developer ID Application: .*\)"$/\1/p' | head -n 1)}
[ -n "$identity" ] || { echo "No Developer ID Application certificate in the keychain" >&2; exit 1; }
echo "Signing with $identity"

# libs/ binaries are copied in unsigned; PyInstaller signs everything it collects
OOPL_SIGN_IDENTITY="$identity" "$python" -m PyInstaller --noconfirm --clean Oopl-Mac.spec
app="$repo/dist/Oopl.app"
version=$(/usr/libexec/PlistBuddy -c "Print CFBundleShortVersionString" "$app/Contents/Info.plist")
archs=$(lipo -archs "$app/Contents/MacOS/Oopl")
case "$archs" in *x86_64*arm64*|*arm64*x86_64*) ;; *) echo "not universal: $archs" >&2; exit 1;; esac
# Each CPU's drag-and-drop folder must have its library, or the app won't start
for folder in osx-arm64-tcl9 osx-x64-tcl9; do
	ls "$app/Contents/Frameworks/tkinterdnd2/tkdnd/$folder/"libtcl9tkdnd*.dylib >/dev/null 2>&1 ||
		{ echo "No tkdnd library in the app's $folder" >&2; exit 1; }
done
# No binary may need a newer macOS than the app says it runs on
min_os=$(/usr/libexec/PlistBuddy -c "Print LSMinimumSystemVersion" "$app/Contents/Info.plist")
too_new=$(find "$app" -type f | while read -r f; do
	file -b "$f" | grep -q '^Mach-O' || continue
	for minos in $(otool -l "$f" | awk '/minos/{print $2} /LC_VERSION_MIN_MACOSX/{getline; getline; print $2}'); do
		[ "$(printf '%s\n%s\n' "$min_os" "$minos" | sort -V | tail -n 1)" = "$min_os" ] || echo "$minos ${f#"$app"/}"
	done
done)
[ -z "$too_new" ] || { echo "Binaries need a newer macOS than $min_os:" >&2; echo "$too_new" >&2; exit 1; }

# Every Mach-O inside must carry our Developer ID and the hardened runtime,
# or notarization rejects it
bad=0
find "$app" -type f | while read -r f; do
	file -b "$f" | grep -q '^Mach-O' || continue
	info=$(codesign -dvv "$f" 2>&1) || { echo "unsigned: $f" >&2; exit 1; }
	case "$info" in *"Authority=Developer ID Application"*) ;; *) echo "not Developer ID: $f" >&2; exit 1;; esac
	case "$info" in *"(runtime)"*) ;; *) echo "no hardened runtime: $f" >&2; exit 1;; esac
done || bad=1
[ "$bad" = 0 ] || exit 1
codesign --verify --deep --strict "$app"
echo "Signature OK"

stage="$repo/release/Oopl"
zip="$repo/release/Oopl-v$version-macOS.zip"
rm -rf "$repo/release"; mkdir -p "$stage"

if [ "${OOPL_NOTARIZE:-1}" != "0" ]; then
	profile=${OOPL_NOTARY_PROFILE:-whorld-notary}
	submit="$repo/release/notarize.zip"
	ditto -c -k --keepParent "$app" "$submit"
	echo "Notarizing (usually a few minutes)..."
	result=$(xcrun notarytool submit "$submit" --keychain-profile "$profile" --wait --output-format json)
	rm -f "$submit"
	id=$(printf '%s' "$result" | sed -n 's/.*"id" *: *"\([^"]*\)".*/\1/p')
	case "$result" in
	*'"status":"Accepted"'*|*'"status" : "Accepted"'*) ;;
	*)
		echo "Notarization failed: $result" >&2
		[ -n "$id" ] && xcrun notarytool log "$id" --keychain-profile "$profile" >&2
		exit 1;;
	esac
	# A zip can't be stapled, so staple the app (Gatekeeper then accepts it offline)
	xcrun stapler staple -q "$app"
	xcrun stapler validate -q "$app"
	spctl --assess --type execute -v "$app"
fi

ditto "$app" "$stage/Oopl.app"
cp LICENSE FFMPEG-LICENSE.txt "$stage/"
ditto -c -k --sequesterRsrc --keepParent "$stage" "$zip"
echo "$zip ($archs)"
