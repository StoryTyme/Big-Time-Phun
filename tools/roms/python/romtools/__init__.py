"""Kid-Boffo's ROM Utilities, the Python version: the same tools as the PowerShell scripts in
tools/roms, for Linux, macOS and Windows. They read and write the same files (databases,
reports, missing lists, exceptions), so either version can work on one collection."""

import os as _os


def _read_version():
    """The version in tools/roms/VERSION, which both the Python and the PowerShell tools read."""
    try:
        with open(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), 'VERSION'),
                  encoding='utf-8-sig') as f:
            return f.readline().strip() or '0.0.0'
    except OSError:
        return '0.0.0'


__version__ = _read_version()
