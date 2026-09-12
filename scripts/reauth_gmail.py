#!/usr/bin/env python3
"""Shim — implementation lives in scripts/ops/reauth_gmail.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "ops" / "reauth_gmail.py"), run_name="__main__")
