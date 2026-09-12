#!/usr/bin/env python3
"""Shim — implementation lives in scripts/rendering/render_card.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "rendering" / "render_card.py"), run_name="__main__")
