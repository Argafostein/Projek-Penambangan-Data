"""Mengambil screenshot nyata dari seluruh panel GUI (Tahap 1 & Tahap 2) menggunakan Qt offscreen.
Simpan gambar ke docs/screenshots/.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt" and os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.log_loader import load_log  # noqa: E402
from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_INDUCTIVE  # noqa: E402
from gui.main_window import MainWindow  # noqa: E402
from gui.workers import shutdown_tasks  # noqa: E402

SAMPLE_XES = ROOT / "sample_data" / "sample_log.xes"
SEPSIS_XES = ROOT / "sample_data" / "Sepsis Cases - Event Log.xes.gz"
OUT_DIR = ROOT / "docs" / "screenshots"


def wait_events(app, count=20, delay=0.03):
    for _ in range(count):
        app.processEvents()
        time.sleep(delay)


def wait_until(app, cond, timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


def capture_all():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)

    win = MainWindow()
    win.resize(1366, 800)
    win.show()
    wait_events(app, 10)

    # --- Bagian 1: Tahap 1 pada sample_log.xes ---
    log = load_log(str(SAMPLE_XES))
    win._on_loaded(log)
    wait_events(app, 15)

    win.show_page(win.dataset_panel)
    wait_events(app, 10)
    win.grab().save(str(OUT_DIR / "01_dataset_status.png"))

    win.show_page(win.overview_panel)
    wait_events(app, 10)
    win.grab().save(str(OUT_DIR / "02_overview.png"))

    win.panel_117.run()
    win.panel_1115.run()
    win.panel_1122.run()
    wait_until(
        app,
        lambda: all(k in win.results for k in ("11.7 A", "11.15", "11.18", "11.22")),
        timeout=30,
    )
    wait_events(app, 12)

    win.show_page(win.panel_117)
    win.panel_117.tabs.setCurrentIndex(2)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "03_exercise_117_c.png"))

    win.panel_117.tabs.setCurrentIndex(4)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "03_exercise_117_e.png"))

    win.show_page(win.panel_1115)
    win.panel_1115.tabs.setCurrentIndex(0)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "04_exercise_1115.png"))

    win.panel_1115.tabs.setCurrentIndex(1)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "05_exercise_1118.png"))

    win.show_page(win.panel_1122)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "06_exercise_1122.png"))

    win.open_in_explorer(win.results["11.15"], "Application_08")
    wait_events(app, 10)
    win.grab().save(str(OUT_DIR / "07_case_explorer_1115.png"))

    win.open_in_explorer(win.results["11.18"], "Application_09")
    wait_events(app, 10)
    win.grab().save(str(OUT_DIR / "08_case_explorer_1118.png"))

    win.open_in_explorer(win.results["11.22"], "Application_01")
    wait_events(app, 10)
    win.grab().save(str(OUT_DIR / "09_case_explorer_1122.png"))

    win.show_page(win.export_panel)
    wait_events(app, 8)
    win.grab().save(str(OUT_DIR / "10_export_panel.png"))

    # --- Bagian 2: Tahap 2 pada Sepsis Cases Event Log asli ---
    if SEPSIS_XES.is_file():
        sepsis_log = load_log(str(SEPSIS_XES))
        win._on_loaded(sepsis_log)
        wait_events(app, 15)

        win.show_page(win.dataset_panel)
        wait_events(app, 8)
        win.grab().save(str(OUT_DIR / "11_sepsis_dataset_status.png"))

        dp = win.discovery_panel
        win.show_page(dp)

        # Alpha Miner
        dp.algo_combo.setCurrentIndex(dp.algo_combo.findData(ALGORITHM_ALPHA))
        dp.run_discovery()
        wait_until(app, lambda: dp.discovery is not None and not dp.is_busy(), timeout=60)
        dp.run_evaluation()
        wait_until(app, lambda: dp.evaluation is not None and not dp.is_busy(), timeout=90)
        dp.scroll.verticalScrollBar().setValue(0)
        dp.tabs.setCurrentIndex(0)
        wait_events(app, 10)
        win.grab().save(str(OUT_DIR / "12_sepsis_alpha_petri.png"))
        dp.scroll.ensureWidgetVisible(dp.interp_text, 0, 40)
        dp.tabs.setCurrentIndex(0)
        wait_events(app, 8)
        win.grab().save(str(OUT_DIR / "13_sepsis_alpha_eval.png"))

        # Inductive Miner
        dp.algo_combo.setCurrentIndex(dp.algo_combo.findData(ALGORITHM_INDUCTIVE))
        dp.run_discovery()
        wait_until(app, lambda: dp.discovery is not None and not dp.is_busy(), timeout=60)
        dp.run_evaluation()
        wait_until(app, lambda: dp.evaluation is not None and not dp.is_busy(), timeout=120)
        dp.scroll.verticalScrollBar().setValue(0)
        dp.tabs.setCurrentIndex(0)
        wait_events(app, 10)
        win.grab().save(str(OUT_DIR / "14_sepsis_inductive_petri.png"))
        dp.scroll.ensureWidgetVisible(dp.interp_text, 0, 40)
        dp.tabs.setCurrentIndex(0)
        wait_events(app, 8)
        win.grab().save(str(OUT_DIR / "15_sepsis_inductive_eval.png"))

    win.close()
    shutdown_tasks()
    print("Semua screenshot berhasil dibuat di:", OUT_DIR)


if __name__ == "__main__":
    capture_all()
