#!/usr/bin/env python3
"""Shim — implementation lives in scripts/tools/handoff.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "tools" / "handoff.py"), run_name="__main__")
