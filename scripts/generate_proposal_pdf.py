#!/usr/bin/env python3
"""Shim — implementation lives in scripts/rendering/generate_proposal_pdf.py. This file keeps existing commands working."""
import runpy, pathlib
runpy.run_path(str(pathlib.Path(__file__).parent / "rendering" / "generate_proposal_pdf.py"), run_name="__main__")
