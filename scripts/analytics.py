#!/usr/bin/env python3
"""Shim — implementation lives in scripts/ops/analytics.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "ops" / "analytics.py"), run_name="__main__")
