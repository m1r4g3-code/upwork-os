#!/usr/bin/env python3
"""Shim — implementation lives in scripts/outreach/email_watcher.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "outreach" / "email_watcher.py"), run_name="__main__")
