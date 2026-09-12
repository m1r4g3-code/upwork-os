#!/usr/bin/env python3
"""Shim — implementation lives in scripts/ops/daily_tracker.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "ops" / "daily_tracker.py"), run_name="__main__")
