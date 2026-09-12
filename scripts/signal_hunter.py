#!/usr/bin/env python3
"""Shim — implementation lives in scripts/outreach/signal_hunter.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "outreach" / "signal_hunter.py"), run_name="__main__")
