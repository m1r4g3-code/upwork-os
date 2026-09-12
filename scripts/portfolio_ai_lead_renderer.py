#!/usr/bin/env python3
"""Shim — implementation lives in scripts/rendering/portfolio_ai_lead_renderer.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "rendering" / "portfolio_ai_lead_renderer.py"), run_name="__main__")
