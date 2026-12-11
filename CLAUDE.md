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
- **Mac releases are signed and notarized** with `sh mac_release.sh` (Developer ID from the keychain, notary profile `whorld-notary`). The version lives in `VERSION` in `Oopl-Mac.spec`. Bundle ID is `biz.sqrl.oopl`: don't change it, because macOS ties permissions to it. UPX must stay off in the Mac spec, because UPX-packed binaries can't be notarized. The Homebrew Python 3.11 build sets the macOS 14 minimum.
- FFmpeg's DXV encoder only supports `dxt1`, so DXV is fixed at "Normal" and the quality slider is disabled for it.
- Tk widgets must only be touched from the main thread. Background work (e.g. duration probing in `start_duration_probe`) returns results via `queue.Queue` polled with `after()`.
- There is no automated test suite. Verify changes by running `process_video_crossfade` against a synthetic clip (`ffmpeg -f lavfi -i testsrc=size=640x360:rate=30:duration=8 test.mp4`) for each format, then building and launching the app.
