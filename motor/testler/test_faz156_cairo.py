"""Faz-156: kodda kullanılan her cairo.OPERATOR_* sabiti kurulu pycairo'da olmalı (OPERATOR_SATURATION
yoktu → Bilgi Topu'nda 'sepya' stilli 5 video kurguda düştü)."""
import re
from pathlib import Path

import cairo


def test_cairo_operator_sabitleri_var():
    eksik = set()
    for p in Path("motor").rglob("*.py"):
        kod = re.sub(r"#.*", "", p.read_text(encoding="utf-8"))
        for ad in re.findall(r"\bcairo\.(OPERATOR_[A-Z_]+)", kod):
            if not hasattr(cairo, ad):
                eksik.add(f"{p}:{ad}")
    assert not eksik, eksik
