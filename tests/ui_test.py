"""Drives Oopl's real App window through its UI behaviours, from source.

    python tests/ui_test.py

Run it with the Python you build with (venv-universal/bin/python on a Mac,
where `arch -x86_64 venv-universal/bin/python tests/ui_test.py` tests the
Intel side under Rosetta). It opens the app window, so it needs a desktop
session. It makes its own test clips in a temporary folder with the same ffmpeg
the app uses (libs/, or PATH), prints a PASS/FAIL line per check, and exits
non-zero if any fails.

What it can't do: a real drag from Finder or Explorer, or real wheel and
trackpad input. It calls the drop handler with the data tkdnd would deliver and
generates the scroll events Tk would send, so after a change to drag-and-drop or
scrolling, also try them by hand.

On macOS with Tk 9 it loads the tkdnd library the app bundles
(libs/tkdnd/osx-*-tcl9, from build_tkdnd_mac.sh) rather than tkinterdnd2's own;
--package-tkdnd uses tkinterdnd2's.
"""
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import tkinter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "desktop_app"))
os.chdir(os.path.join(REPO, "desktop_app"))  # the app finds assets/ relative to here

import main_gui  # noqa: E402
from processor import _find_binary  # noqa: E402
from tkinterdnd2 import TkinterDnD  # noqa: E402

FORMATS = [("MP4", "mp4"), ("HAP", "mov"), ("DXV", "mov"), ("ProRes", "mov"), ("MJPEG", "mov")]
QUEUE_FOLDER_CLIPS = 24  # enough to make the queue scroll


def use_bundled_tkdnd():
    """Load the app's own Tk 9 tkdnd build instead of tkinterdnd2's."""
    folder = os.path.join(REPO, "libs", "tkdnd",
                          "osx-arm64-tcl9" if platform.machine() == "arm64" else "osx-x64-tcl9")
    if not os.path.isdir(folder):
        print(f"NOTE {folder} is missing (run build_tkdnd_mac.sh); using tkinterdnd2's tkdnd", flush=True)
        return
    original = TkinterDnD._require

    def require(tkroot):
        if int(tkroot.tk.call("info", "tclversion").split(".")[0]) < 9:
            return original(tkroot)
        tkroot.tk.call("lappend", "auto_path", folder)
        try:
            TkinterDnD.TkdndVersion = tkroot.tk.call("package", "require", "tkdnd")
        except tkinter.TclError as e:
            raise RuntimeError(f"Unable to load tkdnd library from {folder}: {e}")
        return TkinterDnD.TkdndVersion

    TkinterDnD._require = require


def make_clips(clips):
    ffmpeg = _find_binary("ffmpeg")
    spaced = os.path.join(clips, "clip with spaces.mp4")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=8",
                    "-f", "lavfi", "-i", "sine=d=8", "-shortest", spaced], check=True)
    folder = os.path.join(clips, "folder")
    os.makedirs(folder)
    for i in range(QUEUE_FOLDER_CLIPS):
        shutil.copy(spaced, os.path.join(folder, f"c{i:02}.mp4"))
    return spaced, folder


def main():
    if sys.platform == "darwin" and "--package-tkdnd" not in sys.argv:
        use_bundled_tkdnd()
    clips = tempfile.mkdtemp(prefix="oopl-ui-test-")
    try:
        spaced, folder = make_clips(clips)
        return run(clips, spaced, folder)
    finally:
        shutil.rmtree(clips, ignore_errors=True)


def run(clips, spaced, folder):
    app = main_gui.App()
    tk9 = int(app.tk.call("info", "tclversion").split(".")[0]) >= 9
    tk9_mac = tk9 and sys.platform == "darwin"
    results = []
    steps = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)

    def skip(name, why):
        print(f"SKIP {name}  [{why}]", flush=True)

    def step(f):
        steps.append(f)
        return f

    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.update()
            time.sleep(0.02)

    @step
    def tkdnd_loads():
        version = app.tk.call("package", "present", "tkdnd")
        libs = [lib for lib in app.tk.splitlist(app.tk.call("info", "loaded")) if "tkdnd" in str(lib).lower()]
        check("tkdnd loads", bool(version), f"tkdnd {version}: {libs}")

    @step
    def drop_paths():
        # tkdnd delivers dropped paths space-separated, with braces round paths containing spaces
        app.drop_files(type("DropEvent", (), {"data": "{%s} %s" % (spaced, folder)})())
        n = len(app.queue_items)
        check("drop: braced path + folder", n == 1 + QUEUE_FOLDER_CLIPS, f"{n} queued")

    @step
    def durations():
        deadline = time.time() + 30
        texts = []
        while time.time() < deadline:
            pump(0.2)
            texts = [item["duration_label"].cget("text") for item in app.queue_items]
            if all(t.endswith("s") for t in texts):
                break
        check("duration probe fills labels", texts and all(t.endswith("s") for t in texts),
              ", ".join(sorted(set(texts))))

    @step
    def wheel_scroll():
        if not tk9_mac:
            return skip("wheel scrolling", "macOS with Tk 9 only")
        canvas = app.scroll_queue._parent_canvas
        canvas.yview_moveto(0)
        pump(0.3)
        target = app.queue_items[0]["widget"]
        y0 = canvas.yview()
        # Tk 9 on macOS: one notch of a mouse wheel is a delta of -120
        target.event_generate("<MouseWheel>", delta=-120, x=5, y=5, when="now")
        pump(0.3)
        y1 = canvas.yview()
        check("wheel: one notch scrolls a little, not to the end", 0 < y1[0] - y0[0] < 0.5 and y1[1] < 1.0,
              f"{y0} -> {y1}")
        target.event_generate("<MouseWheel>", delta=120, x=5, y=5, when="now")
        pump(0.3)
        check("wheel: scrolls back up", canvas.yview()[0] < y1[0], f"{canvas.yview()}")

    @step
    def touchpad_scroll():
        if not tk9_mac:
            return skip("trackpad scrolling", "macOS with Tk 9 only")
        canvas = app.scroll_queue._parent_canvas
        canvas.yview_moveto(0)
        pump(0.3)
        y0 = canvas.yview()
        target = app.queue_items[0]["widget"]
        packed = (-40) & 0xffff  # deltaX 0 in the high 16 bits, deltaY -40 pixels in the low 16
        app.tk.call("event", "generate", str(target), "<TouchpadScroll>", "-delta", packed, "-when", "now")
        pump(0.3)
        y1 = canvas.yview()
        check("trackpad: 40 px scrolls the queue", y1[0] > y0[0] and y1[1] < 1.0, f"{y0} -> {y1}")

    @step
    def click_to_edit():
        # CTkLabel's click bindings are on its inner label widget
        app.label_crossfade_val._label.event_generate("<Button-1>", when="now")
        pump(0.3)
        shown = app.entry_crossfade_val.winfo_ismapped()
        app.entry_crossfade_val.delete(0, "end")
        app.entry_crossfade_val.insert(0, "2.5")
        app.entry_crossfade_val.event_generate("<Return>", when="now")
        pump(0.2)
        text = app.label_crossfade_val.cget("text")
        check("click a value to edit, type 2.5, Return", shown and text == "2.5s"
              and abs(app.slider_duration.get() - 2.5) < 1e-6, text)

    @step
    def arrow_keys():
        app.set_focused_slider(app.slider_quality)
        before = app.slider_quality.get()
        app.focus_force()
        pump(0.2)
        app.event_generate("<Right>", when="now")
        pump(0.2)
        after = app.slider_quality.get()
        check("Right arrow nudges the focused slider", after == before + 1, f"{before} -> {after}")

    @step
    def dxv_locks_quality():
        app.seg_format.set("DXV")
        app.update_quality_config()
        pump(0.2)
        disabled = app.slider_quality._state == "disabled"
        app.seg_format.set("MP4")
        app.update_quality_config()
        pump(0.2)
        check("DXV disables the quality slider, MP4 re-enables it", disabled and app.slider_quality._state == "normal")

    def export(fmt, ext):
        out = os.path.join(clips, "out_" + fmt)
        os.makedirs(out)
        app.custom_output_dir = out
        for item in app.queue_items:
            item["var"].set(item["path"] == spaced)
        app.seg_format.set(fmt)
        app.update_quality_config()
        app.textbox_log.delete("1.0", "end")
        app.start_processing()
        deadline = time.time() + 120
        while time.time() < deadline and (app.is_processing or app.btn_process.cget("state") != "normal"):
            pump(0.2)
        pump(0.3)
        files = os.listdir(out)
        log = app.textbox_log.get("1.0", "end")
        check(f"export {fmt} via Start Batch", files == [f"clip with spaces_oopl.{ext}"]
              and "1/1 files processed successfully" in log and app.btn_process.cget("text") == "Start Batch",
              f"{files}")

    for fmt, ext in FORMATS:
        step(lambda fmt=fmt, ext=ext: export(fmt, ext)).__name__ = f"export_{fmt}"

    def run_steps(i=0):
        if i >= len(steps):
            print(f"DONE {sum(results)}/{len(results)} passed", flush=True)
            app.after(200, app.destroy)
            return
        try:
            steps[i]()
        except Exception as e:
            import traceback
            traceback.print_exc()
            check(steps[i].__name__, False, repr(e))
        app.after(300, run_steps, i + 1)

    print(f"arch={platform.machine()} python={platform.python_version()} tk={app.tk.call('info', 'patchlevel')}",
          flush=True)
    app.after(500, run_steps)
    app.mainloop()
    return 0 if results and all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
