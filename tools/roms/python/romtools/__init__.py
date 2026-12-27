"""Kid-Boffo's ROM Utilities, for Windows, Linux and macOS."""

import os as _os


def read_version():
    """The version in tools/roms/VERSION."""
    try:
        with open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), 'VERSION'),
                  encoding='utf-8-sig') as f:
            return f.readline().strip() or '0.0.0'
    except OSError:
        return '0.0.0'


__version__ = read_version()
