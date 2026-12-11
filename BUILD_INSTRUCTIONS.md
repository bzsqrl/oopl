# Oopl Build Instructions

## Windows

Run all commands below from the **project root** (the folder containing `Oopl.spec`). The spec uses relative paths, so building from anywhere else fails.

### Prerequisites

1.  **Python 3.10+** (last built with 3.10.6), with "Add to PATH" enabled during install.
2.  **[7-Zip](https://www.7-zip.org/)**, needed to extract the full FFmpeg build (it's only published as `.7z`).

### 1. Install Dependencies

```powershell
pip install -r requirements.txt
```

A virtual environment (`python -m venv venv`, then `venv\Scripts\activate`) is optional but keeps these packages separate from other projects.

### 2. Prepare FFmpeg Binaries

FFmpeg is bundled into the exe from a `libs` folder. `libs/` is gitignored (the binaries are large), so set it up on each machine:

1.  Download `ffmpeg-release-full.7z` from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) and extract it with 7-Zip.
    > ⚠️ It must be the **full** build. The "essentials" build has **no HAP encoder**, and HAP export fails with "Encoder not found".
2.  Create `libs\` in the project root and copy in:
    - `bin\ffmpeg.exe` from the full build.
    - `ffprobe.exe`: any build works, since it only reads clip durations. The essentials `ffprobe.exe` (~100 MB) keeps the exe much smaller than the full one (~230 MB).
3.  Confirm the encoders are present:
    ```powershell
    libs\ffmpeg.exe -hide_banner -encoders | findstr /R "hap dxv"
    ```
    Both `hap` and `dxv` should be listed.

### 3. Run from Source

```powershell
python desktop_app\main_gui.py
```

The app uses `libs\ffmpeg.exe` and `libs\ffprobe.exe` if present, otherwise falls back to `ffmpeg`/`ffprobe` on your PATH.

### 4. Build the .exe

```powershell
pyinstaller Oopl.spec
```

If `pyinstaller` isn't recognized, use `python -m PyInstaller Oopl.spec`. The build takes about a minute and stops with an error if `libs\` is missing a binary.

### 5. Output

- `dist\Oopl.exe`: a single portable file (~145 MB) with Python, the GUI libraries and FFmpeg inside. Rebuilding **overwrites** it, so rename the previous one first if you want to keep it.
- `build\` holds intermediate files and can be deleted.
- When distributing, zip an `Oopl` folder containing `Oopl.exe`, `LICENSE` and `FFMPEG-LICENSE.txt` (both from the repo root) as `Oopl-vX.Y.Z-Windows.zip`. The MIT license requires its notice to go with copies of Oopl, and FFmpeg is GPL-licensed, so its license must accompany it too.

### Troubleshooting

-   **"Windows protected your PC" (SmartScreen)**: the exe is unsigned. Click *More info → Run anyway*.
-   **Slow first launch**: the one-file exe unpacks itself to a temp folder on each launch, so a few seconds' delay is normal.
-   **HAP export fails with "Encoder not found"**: the bundled `ffmpeg.exe` is not a full build. Redo step 2 and rebuild.
-   **Build fails with "Missing libs\…"**: you're not in the project root, or `libs\` isn't set up (step 2).

---

## macOS

This section explains how to run and build Oopl on macOS. The Mac app is **universal**: one `Oopl.app` runs natively on both Apple Silicon and Intel Macs.

### Prerequisites

1.  **Python 3.15 from [python.org](https://www.python.org/downloads/macos/)**: use the macOS installer (`python-3.15.x-macos11.pkg`), which is universal2 and bundles Tcl/Tk 9. Homebrew's Python **won't work**, because it's built for one CPU type only and PyInstaller can only make a universal app from a universal Python.
    To install only what's needed, without changing your shell profile or adding `/usr/local/bin` links, uncheck everything but **Python Framework** and **Install or upgrade pip** under *Customize*. If you skip that, the installer puts this Python ahead of Homebrew's on your PATH.
2.  **Xcode Command Line Tools** (`xcode-select --install`), to compile the Intel drag-and-drop library (below).
3.  **FFmpeg Binaries**: static `ffmpeg` and `ffprobe` builds (see *Prepare Binaries*).

### Setup

1.  **Clone/Copy Repository**: Get the source code onto your Mac.
2.  **Create the build environment**:
    ```bash
    sh setup_mac_venv.sh
    ```
    This creates `venv-universal` with the pinned versions in `requirements-mac.txt`. Pillow publishes no universal2 wheel, so the script merges its Apple Silicon and Intel wheels into one. (`requirements.txt` is for Windows.)
3.  **Build the Intel drag-and-drop library**:
    ```bash
    sh build_tkdnd_mac.sh
    ```
    Oopl bundles its own universal Tk 9 build of tkinterdnd2's drag-and-drop library (tkdnd), because tkinterdnd2's Tk 9 builds don't cover what the app needs:
    - It has none for Intel. There it falls back to its Tk 8.6 build, which can't load, and the app fails to start with "Unable to load tkdnd library".
    - Its Apple Silicon one needs macOS 14, while the rest of the app runs on macOS 11.

    The script compiles tkdnd from the same source tkinterdnd2 uses (pinned by commit, with the Tcl/Tk sources pinned by checksum) into `libs/tkdnd/osx-arm64-tcl9` and `libs/tkdnd/osx-x64-tcl9`. The spec bundles those in place of tkinterdnd2's own tkdnd files. `mac_release.sh` runs the script automatically if those folders are missing.

### Running from Source

1.  Run the app:
    ```bash
    venv-universal/bin/python desktop_app/main_gui.py
    ```
    *Note: The app uses `libs/ffmpeg` and `libs/ffprobe` if present (see below), otherwise falls back to `ffmpeg`/`ffprobe` on your PATH.*

### Testing

`tests/ui_test.py` opens the app window and runs through its UI behaviours: the drag-and-drop library, dropped files and folders, clip durations, queue scrolling, editing values, arrow keys, and an export in every format. It makes its own test clips and prints a PASS/FAIL line per check:

```bash
venv-universal/bin/python tests/ui_test.py
arch -x86_64 venv-universal/bin/python tests/ui_test.py   # the Intel side, under Rosetta
```

It uses the drag-and-drop library from `libs/tkdnd` (run `build_tkdnd_mac.sh` first), the same one the app bundles. It can't make a real drag from Finder or real trackpad input, so after changing either, try them by hand in the built app.

### Building the .app Bundle

To create a standalone `Oopl.app`, we use PyInstaller.

#### 1. Prepare Binaries
As on Windows, place the `ffmpeg` and `ffprobe` binaries in a `libs` folder inside the project so they can be bundled.

1.  Create a folder named `libs` in the project root.
2.  Download macOS static builds for FFmpeg (e.g., from [evermeet.cx](https://evermeet.cx/ffmpeg/)).
3.  Extract `ffmpeg` and `ffprobe` executables into the `libs/` folder.
    - Structure should be:
      - `root/libs/ffmpeg`
      - `root/libs/ffprobe`
4.  Ensure they are executable:
    ```bash
    chmod +x libs/ffmpeg libs/ffprobe
    ```
5.  Confirm `ffmpeg` has the HAP encoder (some builds omit it, which silently breaks HAP export):
    ```bash
    ./libs/ffmpeg -hide_banner -encoders | grep -E ' (hap|dxv) '
    ```
    Both `hap` and `dxv` should be listed. If `hap` is missing, use a different build (or `brew install ffmpeg` and copy its binaries, noting Homebrew builds are dynamically linked and won't run on other Macs).

#### 2. Run Build
Use the provided Mac spec file:

```bash
venv-universal/bin/python -m PyInstaller Oopl-Mac.spec
```

The spec builds a universal2 app and stops if `libs/tkdnd` is missing. `ffmpeg` and `ffprobe` can stay Intel-only: Intel Macs run them natively, and Apple Silicon Macs run them through Rosetta 2.

#### 3. Output
The built application will be in `dist/Oopl.app`.

#### 4. Signed Release (Developer ID)
Releases are signed with a Developer ID Application certificate and notarized by Apple, so they open without Gatekeeper's warning. One script does the build, signing, notarization, stapling and packaging:

```bash
sh mac_release.sh
```

It produces `release/Oopl-vX.Y.Z-macOS.zip`, with the version taken from `VERSION` in `Oopl-Mac.spec`. Bump it there before each release.

Requirements:
- A **Developer ID Application** certificate (with its private key) in your login keychain. Check with `security find-identity -v -p codesigning`. The script finds it automatically; set `OOPL_SIGN_IDENTITY` if you have more than one.
- Notary credentials stored once with `xcrun notarytool store-credentials whorld-notary --apple-id <you> --team-id <TEAMID>` (it asks for an app-specific password from account.apple.com). To use a different profile name, set `OOPL_NOTARY_PROFILE`.
- The `venv-universal` environment from `setup_mac_venv.sh` (or point `OOPL_PYTHON` at another universal Python with `requirements-mac.txt` installed). The script stops if the Python or the built app isn't universal.
- The minimum macOS version is `LSMinimumSystemVersion` in the spec (11.0, which is also the minimum for python.org's Python and Tk 9). The script stops if any binary in the app needs a newer macOS, or if either drag-and-drop folder is missing its library.

`OOPL_NOTARIZE=0 sh mac_release.sh` signs without notarizing (quicker, for testing). The script stops if any binary in the app lacks the Developer ID signature or the hardened runtime, or if Apple rejects the app, and prints Apple's log in that case.

#### 5. Package an Unsigned Build Manually
If you're not signing, put the app, `LICENSE` and the FFmpeg license in an `Oopl` folder and zip it with `ditto` (Finder's or `zip`'s output can break the app bundle's symlinks and code signature):

```bash
mkdir -p release/Oopl
ditto dist/Oopl.app release/Oopl/Oopl.app
cp LICENSE FFMPEG-LICENSE.txt release/Oopl/
ditto -c -k --sequesterRsrc --keepParent release/Oopl Oopl-vX.Y.Z-macOS.zip
```

### Troubleshooting

-   **"App is damaged" or Security Warning**: macOS blocks unsigned apps (anything not built with `mac_release.sh`). You may need to go to *System Settings > Privacy & Security* to allow it, or run:
    ```bash
    xattr -cr dist/Oopl.app
    ```
-   **TkinterDnD Issues**: If drag-and-drop fails, it's often because `tkinterdnd2` binaries are missing or incompatible. The `.spec` file attempts to collect them automatically.
