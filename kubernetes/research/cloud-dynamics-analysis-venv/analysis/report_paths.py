"""Lokasi output laporan analisis, per versi.

Setiap versi punya folder sendiri di docs/analisis/<versi>/, sehingga versi lama tidak tertimpa.
Versi dipilih lewat variabel lingkungan REPORT_VERSION (default v1):

  REPORT_VERSION=v2 .venv/bin/python analysis/report_figures.py
  REPORT_VERSION=v2 .venv/bin/python analysis/report_build.py
"""
import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
VERSION = os.environ.get("REPORT_VERSION", "v1")
if not re.fullmatch(r"v\d+", VERSION):
    raise SystemExit(f"REPORT_VERSION harus berbentuk v1, v2, ... (sekarang: {VERSION!r})")

DIR = REPO / "docs" / "analisis" / VERSION
FIG = DIR / "figures"
DOC = DIR / f"laporan-analisis-{VERSION}.html"
