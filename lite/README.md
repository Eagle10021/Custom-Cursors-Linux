# CursorPort Lite

A small desktop version of [CursorPort](https://cursorport.01blue.org) for computers where the web
page is heavy. It was made for a 32-bit ThinkPad R51. Choose a Windows cursor pack (folder or
`.zip`), look over the pointers, press **Install and use**.

The conversion is the website's own code, `js/cursorport-core.js`, run by Node, so the themes are the
same. There is no file mapping to edit: names come from the pack's `install.inf`, or from the file
names. Pictures larger than 64 pixels are left out.

Needs Python 3 with GTK 3 (PyGObject), Node 18 or newer, bash and tar.

**From a release:** download `cursorport-lite-*.tar.gz` from the
[releases page](https://github.com/Eagle10021/Custom-Cursors-Linux/releases), then:

    tar -xzf cursorport-lite-*.tar.gz
    sh cursorport-lite-*/install.sh

**From the repository:**

    sh lite/install.sh

Themes are installed to `~/.icons`, which every X cursor library searches; Debian's does not look in
`~/.local/share/icons`, where the website's `install.sh` puts them unless given a folder.

Under [Sticker Desk](https://github.com/Eagle10021/sticker-desk) the pointer changes at once and
stays after a restart. On other desktops the theme is installed and applied the way the website's
`install.sh` does it.

*Made with an LLM (Anthropic's Claude), directed and tried out by the owner for lite. No graphics or images were
generated.*
