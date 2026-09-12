#!/usr/bin/env python3
"""Shim — implementation lives in scripts/intel/yt_transcript.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "intel" / "yt_transcript.py"), run_name="__main__")
