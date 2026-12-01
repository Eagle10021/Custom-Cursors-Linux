#!/bin/sh
# Builds the download for a release:  sh lite/package.sh VERSION   (writes dist/)
set -eu
version=${1:?usage: sh lite/package.sh VERSION}
root=$(cd "$(dirname "$0")/.." && pwd)
name="cursorport-lite-$version"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/$name" "$root/dist"
cp "$root/lite/cursorport_lite.py" "$root/lite/convert.js" "$root/lite/install.sh" "$root/lite/README.md" \
   "$root/js/cursorport-core.js" "$root/LICENSE" "$work/$name/"
chmod 755 "$work/$name/install.sh"
tar -C "$work" --owner=0 --group=0 --sort=name -czf "$root/dist/$name.tar.gz" "$name"
(cd "$root/dist" && sha256sum "$name.tar.gz" > "$name.tar.gz.sha256")
echo "dist/$name.tar.gz"
