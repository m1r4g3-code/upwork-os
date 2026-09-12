#!/usr/bin/env python3
"""Shim — implementation lives in scripts/outreach/prospector.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "outreach" / "prospector.py"), run_name="__main__")
