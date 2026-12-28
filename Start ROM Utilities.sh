#!/bin/sh
# Opens Kid-Boffo's ROM Utilities, which are in tools/roms. With --menu it adds them to your applications menu instead.
exec "$(dirname "$(readlink -f "$0" 2>/dev/null || echo "$0")")/tools/roms/Start ROM Utilities.sh" "$@"
