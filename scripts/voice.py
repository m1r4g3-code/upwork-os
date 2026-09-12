#!/usr/bin/env python3
"""Shim — implementation lives in scripts/tools/voice.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "tools" / "voice.py"), run_name="__main__")
