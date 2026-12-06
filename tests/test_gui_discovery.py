"""Uji integrasi GUI offscreen untuk Process Discovery, Petri Net Viewer, Soundness, Evaluasi & Ekspor."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_INDUCTIVE  # noqa: E402
from utils.experiment_export import (  # noqa: E402
    export_evaluation_csv,
    export_experiment_json,
    export_model_png,
    export_model_pnml,
    export_model_svg,
)

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"
SAMPLE_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "sample_log.xes"


def wait_until(app, cond, timeout=45):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_gui_discovery_viewer_evaluation_and_export(tmp_path):
    from gui.main_window import MainWindow
    from gui.workers import shutdown_tasks

    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    win.show()

    # 1. Import non-BPIC17 log melalui GUI
    win.load_file(str(GENERAL_LOG))
    assert wait_until(app, lambda: win.log is not None and win.log.file_name == "general_hospital_log.xes")
    assert win.dataset_panel.card_cases.value.text() == "4"
    assert win.dataset_panel.card_events.value.text() == "16"
    assert win.dataset_panel.card_activities.value.text() == "5"

    dp = win.discovery_panel
    win.show_page(dp)
    assert win.stack.currentWidget() is dp

    # 2. Jalankan Inductive Miner melalui GUI
    idx_ind = dp.algo_combo.findData(ALGORITHM_INDUCTIVE)
    dp.algo_combo.setCurrentIndex(idx_ind)
    dp.run_discovery()
    assert wait_until(app, lambda: dp.discovery is not None and not dp.is_busy())
    assert dp.discovery.algorithm_key == ALGORITHM_INDUCTIVE
    assert dp.discovery.parameters == {"noise_threshold": 0.0}
    assert dp.viewer._has_model_image is True

    # 3. Uji Zoom & Fit pada PetriNetViewer
    dp.viewer.zoom_in()
    z_in = dp.viewer.view.zoom_factor
    dp.viewer.zoom_out()
    assert dp.viewer.view.zoom_factor < z_in
    dp.viewer.reset_zoom()
    assert dp.viewer.view.zoom_factor == pytest.approx(1.0)
    dp.viewer.fit_to_view()

    # 4. Jalankan Soundness & 4 metrik melalui GUI
    dp.run_evaluation()
    assert wait_until(app, lambda: dp.evaluation is not None and not dp.is_busy())
    assert dp.card_soundness.value.text() in ("Sound", "Not Sound")
    assert dp.card_fitness.value.text() != "N/A"
    assert dp.card_precision.value.text() != "N/A"
    assert dp.card_generalization.value.text() != "N/A"
    assert dp.card_simplicity.value.text() != "N/A"

    # 5. Ekspor hasil aktual (PNG, SVG, PNML, CSV, JSON)
    png_p = tmp_path / "ind.png"
    svg_p = tmp_path / "ind.svg"
    pnml_p = tmp_path / "ind.pnml"
    csv_p = tmp_path / "ind.csv"
    json_p = tmp_path / "ind.json"
    export_model_png(dp.discovery, str(png_p))
    export_model_svg(dp.discovery, str(svg_p))
    export_model_pnml(dp.discovery, str(pnml_p))
    assert export_evaluation_csv(dp.discovery, dp.evaluation, str(csv_p)) == 5
    export_experiment_json(dp.discovery, dp.evaluation, str(json_p))
    assert png_p.stat().st_size > 0
    assert svg_p.stat().st_size > 0
    assert pnml_p.stat().st_size > 0
    assert json.loads(json_p.read_text(encoding="utf-8"))["algorithm_name"] == "Inductive Miner"

    # 6. Jalankan Alpha Miner setelahnya
    idx_alpha = dp.algo_combo.findData(ALGORITHM_ALPHA)
    dp.algo_combo.setCurrentIndex(idx_alpha)
    # Mengganti algoritma otomatis membersihkan model lama
    assert dp.discovery is None
    assert dp.evaluation is None

    dp.run_discovery()
    assert wait_until(app, lambda: dp.discovery is not None and not dp.is_busy())
    assert dp.discovery.algorithm_key == ALGORITHM_ALPHA

    # 7. Navigasi Case Explorer tetap berfungsi meski halaman bertambah
    win.load_file(str(SAMPLE_LOG))
    assert wait_until(app, lambda: win.log is not None and win.log.file_name == "sample_log.xes")
    win.panel_1122.run()
    assert wait_until(app, lambda: "11.22" in win.results)
    win.open_in_explorer(win.results["11.22"], "Application_01")
    assert win.stack.currentWidget() is win.explorer
    assert win.explorer.case_header.text().startswith("<b>Case Application_01")

    # Tidak ada cross-contamination: hasil Tahap 1 tidak mengandung objek Petri net
    assert "net" not in win.results["11.22"]
    assert dp.discovery is None

    win.close()
    shutdown_tasks()
