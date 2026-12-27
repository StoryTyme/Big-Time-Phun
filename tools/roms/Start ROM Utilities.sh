#!/bin/sh
# Opens Kid-Boffo's ROM Utilities on Linux and macOS. The Linux package brings its own Python, in the runtime folder.
# With --menu it adds the window to your applications menu instead.
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")" || exit 1
own=runtime/python/bin/python3
if [ -f "$own" ] && [ "$(uname -s) $(uname -m)" = "Linux x86_64" ]; then
    for f in "$own" runtime/7-Zip/7zz runtime/rclone/rclone; do   # (some programs that unzip forget what may be started)
        [ -x "$f" ] || chmod +x "$f"
    done
    python=$PWD/$own
elif command -v python3 >/dev/null 2>&1; then
    python=python3
else
    echo "Python 3 is not on this computer. On a 64-bit Linux PC, take the zip whose name ends in -linux: it has everything in it."
    exit 1
fi
if [ "$1" = --menu ]; then
    exec "$python" python/romtools.py gui --create-shortcut
fi
exec "$python" python/romtools.py gui "$@"
