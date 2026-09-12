#!/usr/bin/env python3
"""Shim — implementation lives in scripts/intel/project_radar.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "intel" / "project_radar.py"), run_name="__main__")
