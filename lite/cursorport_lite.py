#!/usr/bin/env python3
"""CursorPort Lite: choose a Windows cursor pack, look it over, install it. Three steps, one window.

The conversion is CursorPort's own (cursorport-core.js, run by Node), so the result matches the
website's. Needs Python with GTK 3, Node 18 or newer, bash and tar."""
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

HERE = Path(__file__).resolve().parent
SIZES = (24, 32, 48, 64)
# Where themes go: the one personal folder that every X cursor library searches. Some, such as
# Debian's, do not look in ~/.local/share/icons by themselves.
ICONS = Path.home() / ".icons"


def first_picture(path, wanted=32):
    """The first frame nearest the wanted size from an Xcursor file, as a pixbuf."""
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 12)[0]
    images = []
    for i in range(count):
        kind, size, at = struct.unpack_from("<III", data, 16 + i * 12)
        if kind == 0xFFFD0002:
            images.append((abs(size - wanted), i, at))
    at = min(images)[2]
    width, height = struct.unpack_from("<II", data, at + 16)
    pixels = bytearray(data[at + 36:at + 36 + width * height * 4])
    for i in range(0, len(pixels), 4):  # stored as premultiplied blue, green, red, alpha
        blue, green, red, alpha = pixels[i:i + 4]
        if 0 < alpha < 255:
            blue, green, red = (min(255, v * 255 // alpha) for v in (blue, green, red))
        pixels[i:i + 4] = bytes((red, green, blue, alpha))
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(pixels)), GdkPixbuf.Colorspace.RGB, True, 8,
                                           width, height, width * 4)


def tell_sticker_desk(theme, size):
    """Under Sticker Desk the desktop applies the pointer, so that it keeps the choice."""
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "sticker-desk.sock")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(path)
            s.sendall(f"cursor {size} {theme}".encode())
        return True
    except OSError:
        return False


class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title="CursorPort Lite")
        self.set_default_size(560, 520)
        self.set_icon_name("preferences-desktop-peripherals")
        self.work = None  # the unpacked theme waiting to be installed
        self.theme = ""
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
        self.add(page)

        page.pack_start(self.heading("1. Choose a Windows cursor pack"), False, False, 0)
        row = Gtk.Box(spacing=8)
        self.folder = Gtk.Button(label="Open a folder")
        self.folder.connect("clicked", lambda *_: self.choose(Gtk.FileChooserAction.SELECT_FOLDER))
        self.zip = Gtk.Button(label="Open a .zip")
        self.zip.connect("clicked", lambda *_: self.choose(Gtk.FileChooserAction.OPEN))
        row.pack_start(self.folder, True, True, 0)
        row.pack_start(self.zip, True, True, 0)
        page.pack_start(row, False, False, 0)

        page.pack_start(self.heading("2. Check the pointers"), False, False, 0)
        scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=5,
                                min_children_per_line=3, valign=Gtk.Align.START, margin=6)
        scroll.add(self.grid)
        page.pack_start(scroll, True, True, 0)
        self.status = Gtk.Label(label="Nothing chosen yet.", xalign=0, wrap=True)
        page.pack_start(self.status, False, False, 0)

        page.pack_start(self.heading("3. Install"), False, False, 0)
        row = Gtk.Box(spacing=8)
        row.pack_start(Gtk.Label(label="Size"), False, False, 0)
        self.size = Gtk.ComboBoxText()
        for size in SIZES:
            self.size.append(str(size), str(size))
        self.size.set_active_id("32")
        row.pack_start(self.size, False, False, 0)
        self.install = Gtk.Button(label="Install and use", sensitive=False)
        self.install.get_style_context().add_class("suggested-action")
        self.install.connect("clicked", self.apply)
        row.pack_end(self.install, True, True, 0)
        page.pack_start(row, False, False, 0)
        self.connect("destroy", lambda *_: (self.clear(), Gtk.main_quit()))

    @staticmethod
    def heading(words):
        label = Gtk.Label(xalign=0)
        label.set_markup(f"<b>{words}</b>")
        return label

    def clear(self):
        if self.work:
            shutil.rmtree(self.work, ignore_errors=True)
            self.work = None

    def choose(self, action):
        dialog = Gtk.FileChooserDialog(title="Cursor pack", transient_for=self, action=action)
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Open", Gtk.ResponseType.ACCEPT)
        downloads = Path.home() / "Downloads"
        if downloads.is_dir():
            dialog.set_current_folder(str(downloads))
        if action == Gtk.FileChooserAction.OPEN:
            only = Gtk.FileFilter()
            only.set_name("Zip files")
            only.add_pattern("*.zip")
            only.add_pattern("*.ZIP")
            dialog.add_filter(only)
        chosen = dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if chosen:
            self.load(chosen)

    def load(self, source):
        self.busy(True, "Converting. An animated pack can take a while on an old processor.")
        self.clear()
        for child in self.grid.get_children():
            child.destroy()

        def work():
            folder = tempfile.mkdtemp(prefix="cursorport-")
            try:
                archive = os.path.join(folder, "theme.tar.gz")
                node = shutil.which("node") or shutil.which("nodejs")
                if not node:
                    raise RuntimeError("Node is not installed.")
                done = subprocess.run([node, str(HERE / "convert.js"), source, archive, str(max(SIZES))],
                                      capture_output=True, text=True, timeout=600)
                if done.returncode:
                    raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr else "It failed.")
                report = json.loads(done.stdout)
                subprocess.run(["tar", "-xf", archive, "-C", folder], check=True, capture_output=True)
                GLib.idle_add(self.loaded, folder, report)
            except Exception as error:  # whatever went wrong is shown in the window
                shutil.rmtree(folder, ignore_errors=True)
                GLib.idle_add(self.failed, str(error))

        threading.Thread(target=work, daemon=True).start()

    def busy(self, yes, words):
        self.folder.set_sensitive(not yes)
        self.zip.set_sensitive(not yes)
        self.install.set_sensitive(False)
        self.status.set_text(words)

    def failed(self, words):
        self.busy(False, words)
        return False

    def loaded(self, folder, report):
        self.work, self.theme = folder, report["theme"]
        cursors = Path(folder) / self.theme / "cursors"
        names = {"Normal": "left_ptr", "Working": "progress", "Busy": "wait", "Link": "pointer", "Text": "text",
                 "Precision": "crosshair", "Handwriting": "pencil", "Unavailable": "forbidden",
                 "Not Allowed": "not-allowed", "Help": "help", "Move": "move", "All Scroll": "all-scroll",
                 "Vertical": "ns-resize", "Horizontal": "ew-resize", "Diagonal NW-SE": "nwse-resize",
                 "Diagonal NE-SW": "nesw-resize", "Pin": "pin", "Alternate": "up_arrow", "Person": "person"}
        missing = []
        for role in report["roles"]:
            path = cursors / names.get(role["label"], "")
            if not role["file"] or not path.is_file():
                missing.append(role["label"])
                continue
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            try:
                cell.pack_start(Gtk.Image.new_from_pixbuf(first_picture(path)), False, False, 0)
            except Exception:  # a preview that cannot be drawn does not stop the installation
                cell.pack_start(Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DND), False, False, 0)
            cell.pack_start(Gtk.Label(label=role["label"]), False, False, 0)
            cell.set_tooltip_text(role["file"])
            self.grid.add(cell)
        self.grid.show_all()
        words = f"“{self.theme}” is ready."
        if missing:
            words += " The usual pointer stays for: " + ", ".join(missing) + "."
        if report["errors"]:
            words += f" {len(report['errors'])} file(s) could not be read."
        self.busy(False, words)
        self.install.set_sensitive(True)
        return False

    def apply(self, _button):
        size = self.size.get_active_id()
        script = Path(self.work) / self.theme / "install.sh"
        desk = os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "sticker-desk.sock"))
        done = subprocess.run(["bash", str(script), str(ICONS)], capture_output=True, text=True, timeout=120,
                              env=dict(os.environ, CURSORPORT_APPLY="0" if desk else "1"))
        if done.returncode:
            self.status.set_text("Installing failed: " + (done.stderr.strip().splitlines() or ["unknown"])[-1])
        elif desk and tell_sticker_desk(self.theme, size):
            self.status.set_text(f"“{self.theme}” is in use. Reopen programs to see it in them.")
        else:
            self.status.set_text(f"“{self.theme}” is installed. If the pointer did not change, choose it in the "
                                 "desktop's cursor settings.")


if __name__ == "__main__":
    window = Window()
    window.show_all()
    if len(sys.argv) > 1:
        window.load(sys.argv[1])
    Gtk.main()
