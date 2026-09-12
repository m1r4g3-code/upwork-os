#!/usr/bin/env python3
"""Shim — implementation lives in scripts/intel/market_intel.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "intel" / "market_intel.py"), run_name="__main__")
