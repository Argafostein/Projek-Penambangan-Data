"""Informasi versi pustaka dan Graphviz untuk About serta reproduktibilitas eksperimen."""
from __future__ import annotations

import platform
from importlib import metadata


def get_versions() -> dict[str, str]:
    """Kembalikan versi Python, pustaka utama, serta status executable Graphviz dot."""
    info: dict[str, str] = {"Python": platform.python_version()}
    for pkg in ("pm4py", "pandas", "numpy", "PySide6", "graphviz", "pytest"):
        try:
            info[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            info[pkg] = "tidak terpasang"
    try:
        from core.petri_visualizer import detect_graphviz_status

        gv = detect_graphviz_status()
        info["Graphviz (dot)"] = gv.dot_version if gv.dot_available else "tidak ditemukan"
    except Exception:
        info["Graphviz (dot)"] = "belum diperiksa"
    return info
