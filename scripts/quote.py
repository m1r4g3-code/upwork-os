#!/usr/bin/env python3
"""Shim — implementation lives in scripts/tools/quote.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "tools" / "quote.py"), run_name="__main__")
