#!/usr/bin/env python3
"""Shim — implementation lives in scripts/outreach/follow_up.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "outreach" / "follow_up.py"), run_name="__main__")
