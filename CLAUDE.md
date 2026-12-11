# Oopl

Desktop app (Windows + macOS) that turns video clips into seamless crossfaded VJ loops. Python + CustomTkinter + tkinterdnd2 GUI wrapping FFmpeg; packaged with PyInstaller.

## Layout
- `desktop_app/main_gui.py` — the whole GUI (`App` class). Entry point.
- `desktop_app/processor.py` — builds and runs the FFmpeg command (`process_video_crossfade`, `get_video_duration`).
- `Oopl.spec` (Windows, one-file `.exe`) / `Oopl-Mac.spec` (macOS, `.app` bundle).
- `libs/` — bundled `ffmpeg`/`ffprobe` binaries. **Gitignored**; must be set up per machine (see `BUILD_INSTRUCTIONS.md`).
- `USER_MANUAL.md` and `README.md` are the same document — keep them identical.
- The website, https://oopl.sqrl.biz, lives in its own private repository, `bzsqrl/ooplsqrlbiz` (served by a Cloudflare Worker, editable in the browser at /admin/). It was `docs/` here (GitHub Pages) until 2026-12-07. The site restates features, formats, system requirements and FAQ from the manual; update it (in that repository) when those change.

## Key facts
- `processor._find_binary` looks in `sys._MEIPASS` when frozen, `libs/` when run from source, then falls back to PATH. On macOS the binaries have no `.exe` suffix. The Mac spec bundles them into `bin/`: a bare `ffmpeg` file at the bundle root shadows the `ffmpeg` (ffmpeg-python) package and the app crashes on launch with a circular-import error.
- **FFmpeg build matters.** "Essentials"/minimal builds lack the HAP encoder and HAP export fails with "Encoder not found". Always verify: `ffmpeg -hide_banner -encoders | grep -E ' (hap|dxv) '`. This bug shipped unnoticed in the Windows build from Mar–Oct 2026.
- **Mac releases are signed and notarized** with `sh mac_release.sh` (Developer ID from the keychain, notary profile `whorld-notary`). The version lives in `VERSION` in `Oopl-Mac.spec`. Bundle ID is `biz.sqrl.oopl`: don't change it, because macOS ties permissions to it. UPX must stay off in the Mac spec, because UPX-packed binaries can't be notarized. The Mac app is **universal2**: it needs the python.org Python 3.15 (`venv-universal`, made by `setup_mac_venv.sh`), not Homebrew's single-architecture Python. The app bundles its own universal Tk 9 tkdnd (`build_tkdnd_mac.sh` → `libs/tkdnd/osx-arm64-tcl9` and `osx-x64-tcl9`) in place of tkinterdnd2's. tkinterdnd2 has none for Intel, where the app then won't start, and its Apple Silicon one needs macOS 14, while the minimum is 11. The spec swaps them in after Analysis, because PyInstaller keeps only the first entry for each destination path, and `mac_release.sh` checks that both folders have the library and that no binary needs a newer macOS than `LSMinimumSystemVersion`. On macOS, Tk 9 changed scrolling: `QueueScrollFrame` in `main_gui.py` fixes CustomTkinter's handling of the ±120 wheel delta and adds `<TouchpadScroll>`.
- FFmpeg's DXV encoder only supports `dxt1`, so DXV is fixed at "Normal" and the quality slider is disabled for it.
- Tk widgets must only be touched from the main thread. Background work (e.g. duration probing in `start_duration_probe`) returns results via `queue.Queue` polled with `after()`.
- **Test:** `tests/ui_test.py` opens the real app window and checks the drag-and-drop library loads, drop handling, duration probing, queue scrolling (Tk 9 on macOS), click-to-edit values, arrow keys, the DXV quality lock, and an export in every format through Start Batch. Run it with `venv-universal/bin/python tests/ui_test.py`; on a Mac, also run it under `arch -x86_64` to test the Intel side. It can't do a real Finder or Explorer drag, or real wheel or trackpad input, so try those by hand after changing them. Then build and launch the app.
