"""Menjalankan komputasi berat di thread latar belakang agar GUI tidak membeku."""
from __future__ import annotations

import subprocess
import traceback
from typing import Any, Callable, Optional

from PySide6.QtCore import QThread, Signal

from core.log_loader import LogLoadError

_ACTIVE: list["TaskThread"] = []  # menjaga referensi thread agar tidak dibersihkan GC saat masih berjalan
_SUBPROCESSES: set[subprocess.Popen] = set()


def register_subprocess(proc: subprocess.Popen) -> None:
    """Daftarkan subprocess aktif agar dapat dihentikan aman saat aplikasi ditutup."""
    _SUBPROCESSES.add(proc)


def unregister_subprocess(proc: subprocess.Popen) -> None:
    """Hapus subprocess yang sudah selesai dari daftar pelacakan."""
    _SUBPROCESSES.discard(proc)


def terminate_registered_subprocesses() -> None:
    """Hentikan seluruh subprocess anak yang masih berjalan."""
    for proc in list(_SUBPROCESSES):
        try:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
        except Exception:
            pass
        finally:
            _SUBPROCESSES.discard(proc)


class TaskThread(QThread):
    status = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[..., Any], args: tuple = (), with_progress: bool = False):
        super().__init__()
        self._fn = fn
        self._args = args
        self._with_progress = with_progress

    def run(self) -> None:
        try:
            if self.isInterruptionRequested():
                return
            if self._with_progress:
                result = self._fn(*self._args, progress=self.status.emit)
            else:
                result = self._fn(*self._args)
            if self.isInterruptionRequested():
                return
        except LogLoadError as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001 - semua error dilaporkan ke pengguna
            traceback.print_exc()
            if not self.isInterruptionRequested():
                self.failed.emit(f"Terjadi kesalahan tak terduga ({type(exc).__name__}): {exc}")
            return
        self.succeeded.emit(result)


def run_task(
    fn: Callable[..., Any],
    *args: Any,
    on_success: Callable[[Any], None],
    on_error: Optional[Callable[[str], None]] = None,
    on_status: Optional[Callable[[str], None]] = None,
    with_progress: bool = False,
) -> TaskThread:
    """Jalankan ``fn(*args)`` di thread lain. Callback harus berupa method milik widget."""
    _ACTIVE[:] = [t for t in _ACTIVE if t.isRunning()]
    thread = TaskThread(fn, args, with_progress)
    thread.succeeded.connect(on_success)
    if on_error:
        thread.failed.connect(on_error)
    if on_status:
        thread.status.connect(on_status)
    _ACTIVE.append(thread)
    thread.start()
    return thread


def active_task_count() -> int:
    """Jumlah thread worker yang saat ini masih berjalan."""
    _ACTIVE[:] = [t for t in _ACTIVE if t.isRunning()]
    return len(_ACTIVE)


def shutdown_tasks(timeout_ms: int = 5000) -> None:
    """Hentikan worker secara kooperatif tanpa memakai QThread.terminate() yang tidak aman."""
    terminate_registered_subprocesses()
    for t in list(_ACTIVE):
        if t.isRunning():
            t.requestInterruption()
            t.wait(timeout_ms)
    _ACTIVE[:] = [t for t in _ACTIVE if t.isRunning()]
