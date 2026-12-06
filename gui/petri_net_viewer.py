"""F10 (sisi GUI) - PetriNetViewer interaktif berbasis QGraphicsView + SVG/PNG."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPixmap, QWheelEvent
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QGraphicsSvgItem
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class _ZoomableGraphicsView(QGraphicsView):
    """QGraphicsView dengan zoom mouse wheel dan drag-pan."""

    zoom_changed = Signal(float)

    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
            | QPainter.RenderHint.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._zoom_factor = 1.0

    @property
    def zoom_factor(self) -> float:
        return self._zoom_factor

    def set_zoom(self, factor: float) -> None:
        clamped = max(0.10, min(8.0, factor))
        self.resetTransform()
        self.scale(clamped, clamped)
        self._zoom_factor = clamped
        self.zoom_changed.emit(self._zoom_factor)

    def zoom_by(self, ratio: float) -> None:
        self.set_zoom(self._zoom_factor * ratio)

    def fit_scene(self) -> None:
        rect = self.scene().itemsBoundingRect()
        if rect.isNull() or rect.width() <= 0 or rect.height() <= 0:
            self.set_zoom(1.0)
            return
        self.resetTransform()
        self.fitInView(rect.adjusted(-20, -20, 20, 20), Qt.AspectRatioMode.KeepAspectRatio)
        t = self.transform()
        self._zoom_factor = max(0.05, float(t.m11()))
        self.zoom_changed.emit(self._zoom_factor)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_by(1.15)
        elif delta < 0:
            self.zoom_by(1.0 / 1.15)
        event.accept()


class PetriNetViewer(QWidget):
    """Komponen visualisasi Petri net lengkap dengan kontrol zoom, fit, pan, dan legenda."""

    export_png_requested = Signal()
    export_svg_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._svg_renderer: QSvgRenderer | None = None
        self._has_model_image = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # Toolbar kontrol viewer
        bar = QHBoxLayout()
        self.zoom_in_btn = QPushButton("Zoom In (+)")
        self.zoom_out_btn = QPushButton("Zoom Out (-)")
        self.fit_btn = QPushButton("Fit to View")
        self.reset_zoom_btn = QPushButton("Reset Zoom (100%)")
        self.zoom_label = QLabel("Zoom: 100%")
        self.export_png_btn = QPushButton("Export PNG...")
        self.export_svg_btn = QPushButton("Export SVG...")

        self.zoom_in_btn.clicked.connect(self.zoom_in)
        self.zoom_out_btn.clicked.connect(self.zoom_out)
        self.fit_btn.clicked.connect(self.fit_to_view)
        self.reset_zoom_btn.clicked.connect(self.reset_zoom)
        self.export_png_btn.clicked.connect(self.export_png_requested.emit)
        self.export_svg_btn.clicked.connect(self.export_svg_requested.emit)

        for w in (
            self.zoom_in_btn,
            self.zoom_out_btn,
            self.fit_btn,
            self.reset_zoom_btn,
            self.zoom_label,
        ):
            bar.addWidget(w)
        bar.addStretch(1)
        bar.addWidget(self.export_png_btn)
        bar.addWidget(self.export_svg_btn)
        root.addLayout(bar)

        self.scene = QGraphicsScene(self)
        self.view = _ZoomableGraphicsView(self.scene, self)
        self.view.setMinimumHeight(280)
        self.view.zoom_changed.connect(self._on_zoom_changed)
        root.addWidget(self.view, 1)

        self.status_banner = QLabel("")
        self.status_banner.setWordWrap(True)
        self.status_banner.hide()
        root.addWidget(self.status_banner)

        legend = QFrame()
        legend.setObjectName("petriLegend")
        legend.setStyleSheet(
            "#petriLegend{border:1px solid palette(mid);border-radius:4px;padding:4px;}"
        )
        leg_layout = QVBoxLayout(legend)
        leg_layout.setContentsMargins(8, 4, 8, 4)
        leg_lbl = QLabel(
            "<b>Legenda Petri Net:</b> "
            "<b>Lingkaran</b> = Place (status/kondisi) | "
            "<b>Kotak berlabel</b> = Visible Transition (aktivitas) | "
            "<b>Kotak hitam kecil</b> = Silent Transition / τ (perutean internal) | "
            "<b>Panah</b> = Arc (arah aliran token) | "
            "<b>Titik/Angka Awal &amp; Akhir</b> = Initial Marking &amp; Final Marking."
        )
        leg_lbl.setWordWrap(True)
        leg_layout.addWidget(leg_lbl)
        root.addWidget(legend)

        self.clear_view("Belum ada model Petri net. Pilih algoritma lalu klik 'Run Discovery'.")

    def _on_zoom_changed(self, factor: float) -> None:
        self.zoom_label.setText(f"Zoom: {int(round(factor * 100))}%")

    def _set_controls_enabled(self, enabled: bool) -> None:
        for b in (
            self.zoom_in_btn,
            self.zoom_out_btn,
            self.fit_btn,
            self.reset_zoom_btn,
            self.export_png_btn,
            self.export_svg_btn,
        ):
            b.setEnabled(enabled)

    def clear_view(self, message: str = "Belum ada model Petri net.") -> None:
        self.scene.clear()
        self._svg_renderer = None
        self._has_model_image = False
        self.status_banner.hide()
        item = QGraphicsTextItem(message)
        item.setTextWidth(520)
        self.scene.addItem(item)
        self.scene.setSceneRect(self.scene.itemsBoundingRect())
        self.view.set_zoom(1.0)
        self._set_controls_enabled(False)

    def show_error(self, message: str) -> None:
        self.clear_view("Visualisasi Petri net tidak tersedia.")
        self.status_banner.setText(f"<b>Catatan Visualisasi:</b> {message}")
        self.status_banner.show()

    def load_svg_bytes(self, svg_bytes: bytes, png_bytes: bytes = b"") -> bool:
        """Tampilkan gambar SVG vektor di dalam QGraphicsView (fallback ke PNG bila perlu)."""
        self.scene.clear()
        self.status_banner.hide()

        if svg_bytes:
            renderer = QSvgRenderer(svg_bytes)
            if renderer.isValid():
                self._svg_renderer = renderer
                item = QGraphicsSvgItem()
                item.setSharedRenderer(renderer)
                self.scene.addItem(item)
                self.scene.setSceneRect(item.boundingRect())
                self._has_model_image = True
                self._set_controls_enabled(True)
                self.fit_to_view()
                return True

        if png_bytes:
            pix = QPixmap()
            if pix.loadFromData(png_bytes, "PNG"):
                item = QGraphicsPixmapItem(pix)
                self.scene.addItem(item)
                self.scene.setSceneRect(item.boundingRect())
                self._has_model_image = True
                self._set_controls_enabled(True)
                self.fit_to_view()
                return True

        self.show_error("Gagal memuat hasil render SVG maupun PNG Petri net.")
        return False

    def zoom_in(self) -> None:
        if self._has_model_image:
            self.view.zoom_by(1.25)

    def zoom_out(self) -> None:
        if self._has_model_image:
            self.view.zoom_by(0.8)

    def fit_to_view(self) -> None:
        if self._has_model_image:
            self.view.fit_scene()

    def reset_zoom(self) -> None:
        if self._has_model_image:
            self.view.set_zoom(1.0)
