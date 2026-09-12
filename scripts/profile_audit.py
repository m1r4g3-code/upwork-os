#!/usr/bin/env python3
"""Shim — implementation lives in scripts/intel/profile_audit.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "intel" / "profile_audit.py"), run_name="__main__")
