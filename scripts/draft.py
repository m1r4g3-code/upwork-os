#!/usr/bin/env python3
"""Shim — implementation lives in scripts/ops/draft.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "ops" / "draft.py"), run_name="__main__")
