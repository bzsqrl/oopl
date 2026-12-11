# -*- mode: python ; coding: utf-8 -*-
import sys
import os
from PyInstaller.utils.hooks import collect_data_files

# ----------------------------------------------------------------------------
# USER CONFIGURATION REQUIRED:
# ----------------------------------------------------------------------------
# 1. Download static builds of ffmpeg and ffprobe for macOS (Intel or Apple Silicon).
#    ffmpeg must include the HAP encoder - check with: ./libs/ffmpeg -encoders | grep hap
# 2. Place them in a "libs" folder in this project root, OR update the paths below.
# ----------------------------------------------------------------------------

ffmpeg_path = './libs/ffmpeg'    # Path to your ffmpeg binary
ffprobe_path = './libs/ffprobe'  # Path to your ffprobe binary

# Verify files exist - a build without them produces an app that cannot export
for path in (ffmpeg_path, ffprobe_path):
    if not os.path.exists(path):
        raise SystemExit(f"Missing {path} - see BUILD_INSTRUCTIONS.md")
# Into bin/, not '.': a top-level "ffmpeg" file shadows the ffmpeg-python package
binaries_list = [(ffmpeg_path, 'bin'), (ffprobe_path, 'bin')]

# Our own universal Tk 9 drag-and-drop library (build_tkdnd_mac.sh), in place of
# tkinterdnd2's: it has none for Intel Macs (the app won't start there without
# one), and its Apple silicon one needs macOS 14 (ours, like the app, needs 11).
tkdnd_dir = './libs/tkdnd'
tkdnd_folders = ('osx-arm64-tcl9', 'osx-x64-tcl9')
for folder in tkdnd_folders:
    if not os.path.isdir(os.path.join(tkdnd_dir, folder)):
        raise SystemExit(f"Missing {tkdnd_dir}/{folder} - run: sh build_tkdnd_mac.sh")

# ----------------------------------------------------------------------------

VERSION = '1.1.0'

# Developer ID signing (hardened runtime + timestamp). mac_release.sh sets this
# from the keychain; unset, PyInstaller signs ad hoc.
codesign_identity = os.environ.get('OOPL_SIGN_IDENTITY') or None

datas = []
datas += collect_data_files('customtkinter')
datas += collect_data_files('tkinterdnd2')
datas += [('assets', 'assets')] # In-app logo

a = Analysis(
    ['desktop_app/main_gui.py'],
    pathex=[],
    binaries=binaries_list,
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# Replace everything the hooks bundle under tkinterdnd2/tkdnd (its libraries for
# every OS) with our two folders. This is done after Analysis, not via datas:
# PyInstaller keeps only the first entry for a destination path, which would be
# tkinterdnd2's own osx-arm64-tcl9 library, not ours.
a.datas = [e for e in a.datas if not e[0].startswith('tkinterdnd2/tkdnd/')]
a.binaries = [e for e in a.binaries if not e[0].startswith('tkinterdnd2/tkdnd/')]
for folder in tkdnd_folders:
    for name in sorted(os.listdir(os.path.join(tkdnd_dir, folder))):
        src = os.path.abspath(os.path.join(tkdnd_dir, folder, name))
        dest = f'tkinterdnd2/tkdnd/{folder}/{name}'
        if name.endswith('.dylib'):
            a.binaries.append((dest, src, 'BINARY'))  # signed like the other binaries
        else:
            a.datas.append((dest, src, 'DATA'))

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Oopl',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch='universal2',  # Apple silicon + Intel
    codesign_identity=codesign_identity,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Oopl',
)

app = BUNDLE(
    coll,
    name='Oopl.app',
    icon='assets/icon.icns',
    bundle_identifier='biz.sqrl.oopl',
    version=VERSION,
    info_plist={
        'CFBundleVersion': VERSION,
        'LSMinimumSystemVersion': '11.0',
        'NSHumanReadableCopyright': 'Copyright © 2026 Jeff Matson',
    },
)
