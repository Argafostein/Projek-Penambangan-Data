"""F10 - Visualisasi dan ekspor Petri net menggunakan mekanisme resmi PM4Py + Graphviz."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any, Optional

import pm4py

GRAPHVIZ_INSTALL_GUIDE = (
    "Executable Graphviz 'dot' belum ditemukan di sistem.\n"
    "1. Pastikan paket Python terpasang: python -m pip install graphviz\n"
    "2. Unduh dan pasang Graphviz dari https://graphviz.org/download/ (Windows: winget install Graphviz.Graphviz).\n"
    "3. Pastikan folder bin Graphviz (mis. C:\\Program Files\\Graphviz\\bin) masuk ke PATH sistem.\n"
    "4. Verifikasi di terminal: dot -V"
)

_COMMON_DOT_DIRS = (
    r"C:\Program Files\Graphviz\bin",
    r"C:\Program Files (x86)\Graphviz\bin",
    r"C:\Program Files (x86)\Disco\dot",
    r"C:\ProgramData\chocolatey\bin",
    r"C:\Graphviz\bin",
    "/usr/bin",
    "/usr/local/bin",
    "/opt/homebrew/bin",
)


@dataclass(frozen=True)
class GraphvizStatus:
    """Status dependency Python graphviz dan executable sistem dot secara terpisah."""

    python_package_available: bool
    python_package_version: str
    dot_available: bool
    dot_path: Optional[str]
    dot_version: str
    install_instructions: str


@dataclass
class RenderedPetriNet:
    """Hasil rendering Petri net dalam format SVG dan/atau PNG."""

    success: bool
    svg_bytes: bytes = b""
    png_bytes: bytes = b""
    error_message: str = ""
    graphviz_status: Optional[GraphvizStatus] = None


def find_dot_executable() -> Optional[str]:
    """Temukan executable Graphviz 'dot' di PATH atau lokasi instalasi umum."""
    found = shutil.which("dot")
    if found:
        return found

    exe_name = "dot.exe" if os.name == "nt" else "dot"
    for directory in _COMMON_DOT_DIRS:
        candidate = Path(directory) / exe_name
        if candidate.is_file():
            # Tambahkan ke PATH proses agar library graphviz/PM4Py langsung menemukannya.
            cur_path = os.environ.get("PATH", "")
            if str(candidate.parent) not in cur_path.split(os.pathsep):
                os.environ["PATH"] = str(candidate.parent) + os.pathsep + cur_path
            return str(candidate)
    return None


def detect_graphviz_status() -> GraphvizStatus:
    """Periksa paket Python graphviz dan executable dot secara terpisah."""
    pkg_ok = importlib.util.find_spec("graphviz") is not None
    pkg_ver = "tidak terpasang"
    if pkg_ok:
        try:
            pkg_ver = metadata.version("graphviz")
        except metadata.PackageNotFoundError:
            pkg_ver = "terpasang"

    dot_path = find_dot_executable()
    dot_ok = False
    dot_ver = "tidak ditemukan"
    if dot_path:
        try:
            proc = subprocess.run(
                [dot_path, "-V"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            out = (proc.stderr or proc.stdout or "").strip()
            if proc.returncode == 0 or "graphviz" in out.lower():
                dot_ok = True
                dot_ver = out or dot_path
        except Exception as exc:
            dot_ver = f"gagal dieksekusi ({exc})"

    return GraphvizStatus(
        python_package_available=pkg_ok,
        python_package_version=pkg_ver,
        dot_available=dot_ok,
        dot_path=dot_path,
        dot_version=dot_ver,
        install_instructions="" if (pkg_ok and dot_ok) else GRAPHVIZ_INSTALL_GUIDE,
    )


def _rasterize_svg_in_process(svg_bytes: bytes, scale: float = 2.0) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    renderer = QSvgRenderer(svg_bytes)
    if not renderer.isValid():
        return b""
    size = renderer.defaultSize()
    w = max(1, int(round(size.width() * scale)))
    h = max(1, int(round(size.height() * scale)))
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.white)
    painter = QPainter(img)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(painter)
    painter.end()

    buf = QByteArray()
    qbuf = QBuffer(buf)
    qbuf.open(QIODevice.OpenModeFlag.WriteOnly)
    ok = img.save(qbuf, "PNG")
    qbuf.close()
    return bytes(buf) if ok else b""


def _svg_bytes_to_png_bytes(svg_bytes: bytes, scale: float = 2.0) -> bytes:
    """Rasterisasi SVG resmi PM4Py ke PNG via QtSvg bila Graphviz dot tidak memiliki plugin PNG."""
    if not svg_bytes:
        return b""
    try:
        from PySide6.QtCore import QThread
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None and QThread.currentThread() == app.thread():
            return _rasterize_svg_in_process(svg_bytes, scale=scale)
    except Exception:
        pass

    # Jalankan di subprocess offscreen bila belum ada QApplication atau dipanggil dari worker thread.
    import sys

    script = (
        "import os, sys\n"
        "os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
        "if os.name == 'nt' and os.path.isdir(r'C:\\Windows\\Fonts'):\n"
        "    os.environ.setdefault('QT_QPA_FONTDIR', r'C:\\Windows\\Fonts')\n"
        "from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt\n"
        "from PySide6.QtGui import QImage, QPainter\n"
        "from PySide6.QtSvg import QSvgRenderer\n"
        "from PySide6.QtWidgets import QApplication\n"
        "app = QApplication([])\n"
        "svg = open(sys.argv[1], 'rb').read()\n"
        "r = QSvgRenderer(svg)\n"
        "if not r.isValid(): sys.exit(1)\n"
        "s = r.defaultSize()\n"
        "sc = float(sys.argv[3])\n"
        "img = QImage(max(1, int(round(s.width()*sc))), max(1, int(round(s.height()*sc))), QImage.Format.Format_ARGB32)\n"
        "img.fill(Qt.GlobalColor.white)\n"
        "p = QPainter(img)\n"
        "p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)\n"
        "r.render(p)\n"
        "p.end()\n"
        "if not img.save(sys.argv[2], 'PNG'): sys.exit(1)\n"
    )
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            svg_p = Path(tmpdir) / "in.svg"
            png_p = Path(tmpdir) / "out.png"
            svg_p.write_bytes(svg_bytes)
            proc = subprocess.run(
                [sys.executable, "-c", script, str(svg_p), str(png_p), str(scale)],
                capture_output=True,
                timeout=15,
                check=False,
            )
            if proc.returncode == 0 and png_p.is_file():
                return png_p.read_bytes()
    except Exception:
        return b""
    return b""


def render_petri_net(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    rankdir: str = "LR",
    include_png: bool = True,
) -> RenderedPetriNet:
    """Render objek Petri net PM4Py ke SVG (utama) dan PNG via ``pm4py.save_vis_petri_net``."""
    gv_status = detect_graphviz_status()
    if not gv_status.python_package_available or not gv_status.dot_available:
        missing_parts = []
        if not gv_status.python_package_available:
            missing_parts.append("paket Python 'graphviz' belum terpasang")
        if not gv_status.dot_available:
            missing_parts.append("executable Graphviz 'dot' tidak ditemukan")
        return RenderedPetriNet(
            success=False,
            error_message="; ".join(missing_parts) + ".\n\n" + GRAPHVIZ_INSTALL_GUIDE,
            graphviz_status=gv_status,
        )

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            svg_path = Path(tmpdir) / "petri_net.svg"
            pm4py.save_vis_petri_net(
                net,
                initial_marking,
                final_marking,
                str(svg_path),
                rankdir=rankdir,
            )
            if not svg_path.is_file() or svg_path.stat().st_size == 0:
                return RenderedPetriNet(
                    success=False,
                    error_message="PM4Py tidak menghasilkan berkas SVG yang valid.",
                    graphviz_status=gv_status,
                )
            svg_bytes = svg_path.read_bytes()

            png_bytes = b""
            if include_png:
                png_path = Path(tmpdir) / "petri_net.png"
                try:
                    pm4py.save_vis_petri_net(
                        net,
                        initial_marking,
                        final_marking,
                        str(png_path),
                        rankdir=rankdir,
                    )
                    if png_path.is_file() and png_path.stat().st_size > 0:
                        png_bytes = png_path.read_bytes()
                except Exception:
                    png_bytes = b""
                if not png_bytes:
                    png_bytes = _svg_bytes_to_png_bytes(svg_bytes)

            return RenderedPetriNet(
                success=True,
                svg_bytes=svg_bytes,
                png_bytes=png_bytes,
                graphviz_status=gv_status,
            )
    except Exception as exc:
        return RenderedPetriNet(
            success=False,
            error_message=f"Gagal merender Petri net melalui PM4Py/Graphviz: {exc}",
            graphviz_status=gv_status,
        )


def save_petri_net_image(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    target_path: str,
    rankdir: str = "LR",
) -> str:
    """Simpan visualisasi Petri net ke file PNG atau SVG via PM4Py."""
    gv_status = detect_graphviz_status()
    if not gv_status.python_package_available or not gv_status.dot_available:
        raise RuntimeError("Graphviz tidak siap untuk ekspor gambar.\n" + GRAPHVIZ_INSTALL_GUIDE)

    out = Path(target_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        pm4py.save_vis_petri_net(
            net,
            initial_marking,
            final_marking,
            str(out),
            rankdir=rankdir,
        )
        if out.is_file() and out.stat().st_size > 0:
            return str(out)
    except Exception:
        if out.suffix.lower() != ".png":
            raise

    # Fallback resmi: render SVG via PM4Py lalu rasterisasi ke PNG jika dot tidak mendukung -Tpng.
    if out.suffix.lower() == ".png":
        rendered = render_petri_net(net, initial_marking, final_marking, rankdir=rankdir, include_png=False)
        if rendered.success:
            png_bytes = _svg_bytes_to_png_bytes(rendered.svg_bytes)
            if png_bytes:
                out.write_bytes(png_bytes)
                return str(out)

    raise RuntimeError(f"Berkas gambar gagal dibuat: {target_path}")


def save_petri_net_pnml(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    target_path: str,
) -> str:
    """Simpan model Petri net ke format standar PNML melalui ``pm4py.write_pnml``."""
    out = Path(target_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pm4py.write_pnml(net, initial_marking, final_marking, str(out))
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"Berkas PNML gagal dibuat: {target_path}")
    return str(out)
