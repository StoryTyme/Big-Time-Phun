#!/usr/bin/env python3
"""Runs romtools from this folder without installing it: ./romtools.py clean-roms --only GB"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from romtools import selfupdate

selfupdate.recover()   # (an update that was cut off)
from romtools.__main__ import main  # noqa: E402

sys.exit(main())
