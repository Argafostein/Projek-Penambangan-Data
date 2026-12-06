"""Uji state management GUI: double-click guard, reset, pergantian dataset, stale callback, error."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.log_loader import load_log  # noqa: E402
from core.process_discovery import ALGORITHM_ALPHA, discover_petri_net  # noqa: E402
from gui.panel_discovery import (  # noqa: E402
    STATE_DISCOVERY_COMPLETED,
    STATE_EVALUATION_COMPLETED,
    STATE_LOG_READY,
    STATE_NO_LOG,
)

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"
SAMPLE_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "sample_log.xes"


def wait_until(app, cond, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_state_guards_double_click_stale_worker_and_reset(monkeypatch):
    from gui.main_window import MainWindow
    from gui.workers import shutdown_tasks
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Ok)

    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    dp = win.discovery_panel

    assert dp.current_state() == STATE_NO_LOG
    assert not dp.run_discovery_btn.isEnabled()
    assert not dp.eval_btn.isEnabled()

    # Load dataset pertama
    log1 = load_log(str(GENERAL_LOG))
    win._on_loaded(log1)
    assert dp.current_state() == STATE_LOG_READY
    assert dp.run_discovery_btn.isEnabled()
    assert not dp.eval_btn.isEnabled()

    # Double-click Run Discovery: klik kedua diabaikan saat busy
    dp.run_discovery()
    assert dp.is_busy()
    assert not dp.run_discovery_btn.isEnabled()
    dp.run_discovery()  # harus aman / no-op
    assert wait_until(app, lambda: dp.discovery is not None and not dp.is_busy())
    assert dp.current_state() == STATE_DISCOVERY_COMPLETED
    assert dp.eval_btn.isEnabled()

    # Evaluasi
    dp.run_evaluation()
    assert wait_until(app, lambda: dp.evaluation is not None and not dp.is_busy())
    assert dp.current_state() == STATE_EVALUATION_COMPLETED

    # Simulasi callback worker usang (generation_id lama) -> harus diabaikan!
    old_disc = discover_petri_net(log1, ALGORITHM_ALPHA, log_generation_id=1)
    log2 = load_log(str(SAMPLE_LOG))
    win._on_loaded(log2)
    assert dp.current_state() == STATE_LOG_READY
    assert dp.discovery is None
    assert dp.evaluation is None

    dp._on_discovery_done((1, old_disc, None))
    assert dp.discovery is None  # hasil generasi lama ditolak

    # Impor file gagal tidak menimpa log aktif
    win._on_load_failed("File rusak")
    assert win.log is log2
    assert dp.current_state() == STATE_LOG_READY

    # Jalankan discovery pada log2 lalu Reset Model
    dp.run_discovery()
    assert wait_until(app, lambda: dp.discovery is not None and not dp.is_busy())
    dp.reset()
    assert dp.discovery is None
    assert dp.evaluation is None
    assert dp.current_state() == STATE_LOG_READY
    assert dp.card_fitness.value.text() == "-"

    win.close()
    shutdown_tasks()
