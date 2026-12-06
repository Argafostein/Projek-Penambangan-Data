# Laporan Pengujian Sistem Tahap 2 (`TAHAP2_TEST_REPORT.md`)

**Aplikasi:** Process Mining Studio — PM4Py Desktop Analyzer  
**Status Akhir:** **57 Passed, 0 Failed, 0 Skipped (100% Lulus)**

---

## 1. Lingkungan Pengujian (*Test Environment*)

- **OS:** Windows (`win32`)
- **Python:** `3.11.9`
- **PM4Py:** `2.7.23.15`
- **PySide6:** `6.12.0`
- **pandas:** `3.0.6`
- **numpy:** `2.4.6`
- **graphviz (Python):** `0.21`
- **Graphviz (`dot`):** `dot - graphviz version 13.1.0 (20250701.0955)` (`C:\Program Files (x86)\Disco\dot\dot.exe`, terdeteksi otomatis oleh `core/petri_visualizer.py`)
- **pytest:** `9.2.0`

---

## 2. Perintah Pengujian yang Dijalankan (Setelah Edit Terakhir)

| Perintah | Cakupan | Passed | Failed | Skipped | Durasi |
|---|---|---:|---:|---:|---:|
| `python -m compileall -q core gui utils main.py run_tests.py` | Kompilasi bytecode seluruh modul | OK (exit 0) | 0 | 0 | <1 s |
| `python run_tests.py --unit` | Seluruh unit test logika bisnis (`core/` & `utils/`) | **52** | **0** | **0** | **6.35 s** |
| `python run_tests.py` | Unit test + integrasi GUI offscreen | **57** | **0** | **0** | **9.45 s** |
| `python -m pytest -v` | Eksekusi langsung `pytest` seluruh suite | **57** | **0** | **0** | **7.62 s** |
| Desktop launch smoke (`MainWindow.show()` native Windows) | Membuka jendela GUI nyata non-offscreen | OK (exit 0) | 0 | 0 | ~1.5 s |

---

## 3. Rincian Suite Pengujian

| File Test | Jumlah Test | Passed | Failed | Skipped | Fokus Pengujian |
|---|---:|---:|---:|---:|---|
| `tests/test_exercise_117.py` | 7 | 7 | 0 | 0 | Regresi Tahap 1: Exercise 11.7 A–E, overlap, endpoint, cycle time |
| `tests/test_exercise_1115_1118.py` | 10 | 10 | 0 | 0 | Regresi Tahap 1: lifecycle `complete`, resource identik/kosong |
| `tests/test_exercise_1122.py` | 9 | 9 | 0 | 0 | Regresi Tahap 1: eventually follows & denominator |
| `tests/test_overview_export.py` | 3 | 3 | 0 | 0 | Regresi Tahap 1: overview & CSV export |
| `tests/test_log_loader.py` | 11 | 11 | 0 | 0 | F01/F08: XES, `.xes.gz`, error file, missing timestamp, blank case/activity, empty log, identical timestamps |
| `tests/test_pm4py_adapter.py` | 2 | 2 | 0 | 0 | Adapter deterministik tanpa mutasi in-place, tie-break `position`, subset berbasis case |
| `tests/test_process_discovery.py` | 2 | 2 | 0 | 0 | Alpha Miner (default), Inductive Miner (`noise_threshold=0.0`), konsistensi input & direct API check |
| `tests/test_model_evaluation.py` | 5 | 5 | 0 | 0 | Return tuple `check_soundness`, Sound/Not Sound/N/A, 4 metrik vs direct PM4Py, error independen, `0.0` vs `N/A`, NaN |
| `tests/test_petri_visualizer.py` | 2 | 2 | 0 | 0 | Deteksi Graphviz, render SVG & PNG, ekspor PNG/SVG/PNML, pesan error bila Graphviz tidak ada |
| `tests/test_experiment_export.py` | 1 | 1 | 0 | 0 | Ekspor CSV evaluasi, JSON eksperimen, PNG/SVG/PNML, dan pelestarian nilai literal `N/A` |
| `tests/test_gui_smoke.py` | 1 | 1 | 0 | 0 | Regresi GUI Tahap 1: import -> overview -> 11.22 -> explorer -> export -> reset |
| `tests/test_gui_117.py` | 1 | 1 | 0 | 0 | Regresi GUI Tahap 1: Panel 11.7 A–E |
| `tests/test_gui_1115_1118.py` | 1 | 1 | 0 | 0 | Regresi GUI Tahap 1: Panel 11.15 & 11.18 |
| `tests/test_gui_discovery.py` | 1 | 1 | 0 | 0 | GUI Tahap 2 E2E: import non-BPIC17, Inductive & Alpha, viewer zoom/fit, soundness, 4 metrik, ekspor, navigasi Explorer |
| `tests/test_gui_state_management.py` | 1 | 1 | 0 | 0 | Double-click guard, stale worker (`log_generation_id`), error import tidak menimpa log, reset |
| **TOTAL** | **57** | **57** | **0** | **0** | **100% Lulus** |

---

## 4. Bug yang Ditemukan Selama Pengujian, Root Cause & Perbaikan

1. **Bug: Graphviz `dot.exe` tidak ada di `PATH` sistem dan versi `dot.exe` bawaan Disco tidak memiliki plugin `-Tpng`**
   - *Gejala:* `shutil.which("dot")` mengembalikan `None`; saat `dot.exe` dari `C:\Program Files (x86)\Disco\dot\dot.exe` digunakan, `pm4py.save_vis_petri_net(..., "*.png")` gagal dengan pesan `Format: "png" not recognized`.
   - *Root Cause:* Lingkungan Windows hanya memiliki `dot.exe` minimal di folder Disco (yang mendukung `svg` tetapi tidak dikompilasi dengan library PNG/Cairo).
   - *Perbaikan:* `core/petri_visualizer.py` memindai lokasi standar Graphviz dan mendeteksi `dot.exe`, memprioritaskan SVG resmi PM4Py untuk `PetriNetViewer`, serta menyediakan fallback rasterisasi SVG resmi PM4Py menjadi PNG via `QSvgRenderer` apabila `dot` tidak mendukung `-Tpng`.
2. **Bug: Crash Qt `QImage`/`QSvgRenderer` saat ekspor PNG dipanggil tanpa `QApplication` atau dari thread non-GUI**
   - *Gejala:* `test_export_experiment_files_and_na_handling` sempat crash ketika dijalankan di mode `--unit` (tanpa instance `QApplication`).
   - *Root Cause:* Penggunaan `QSvgRenderer`/`QImage` tanpa `QApplication` aktif pada Windows PySide6 tidak aman.
   - *Perbaikan:* `_svg_bytes_to_png_bytes` di `core/petri_visualizer.py` mengecek apakah `QApplication.instance()` ada dan berada di GUI main thread; jika tidak, rasterisasi dijalankan dalam subprocess `offscreen` ringan yang menginisialisasi `QApplication` dan `QT_QPA_FONTDIR=C:\Windows\Fonts`.
3. **Bug: `pm4py.check_soundness` mengalami hang jangka panjang pada Petri net paralel besar (Inductive Miner pada Sepsis)**
   - *Gejala:* Pemanggilan `pm4py.check_soundness` pada model Inductive Miner Sepsis (`39` place, `50` transition, `34` silent transition) tidak selesai setelah >20 detik di `minimal_coverability_graph` Woflan.
   - *Root Cause:* Ledakan ruang keadaan (*state-space explosion*) akibat banyak blok paralel dan transisi $\tau$ bersarang.
   - *Perbaikan:* `core/model_evaluation.py` menjalankan `pm4py.check_soundness` untuk net berukuran besar dalam subprocess ber-timeout (`25 detik`) yang terdaftar pada `gui/workers.py`. Jika timeout terlampaui, proses anak dihentikan bersih dan status dikembalikan sebagai `N/A` beserta alasan teknisnya tanpa memblokir 4 metrik kualitas lainnya.
4. **Bug: Navigasi Case Explorer bergantung indeks numerik `setCurrentRow(5)` & validasi spasi pada `case_id`/`activity`**
   - *Root Cause:* `gui/main_window.py` memakai indeks hard-coded; `core/log_loader.py` hanya mengecek `.isna()`.
   - *Perbaikan:* Menggunakan `show_page(widget)` berbasis referensi widget dan `_is_blank_or_na()` di `core/log_loader.py`.

---

## 5. Pengujian Dataset Nyata & Keterbatasan yang Masih Tersedia

- **`sample_data/sample_log.xes` (10 case, 23 event):** Diuji penuh (Tahap 1 & Tahap 2) — seluruh hasil eksak Tahap 1 tetap terjaga 100%.
- **`sample_data/general_hospital_log.xes` (4 case, 16 event, non-BPIC17):** Diuji penuh melalui unit test & GUI offscreen test — membuktikan tidak ada ketergantungan nama aktivitas BPIC17.
- **`sample_data/Sepsis Cases - Event Log.xes.gz` (1.050 case, 15.214 event, 16 aktivitas):** Diuji penuh melalui `tools/run_sepsis_experiment.py` dan `tools/capture_screenshots.py` (lihat `docs/TAHAP2_EXPERIMENT_RESULTS.md`).
- **Keterbatasan yang dicatat jujur:**
  1. File penuh `BPI Challenge 2017.xes` (~550 MB) tidak tersedia dalam repositori, sehingga validasi langsung terhadap log BPIC17 penuh belum dijalankan di sesi ini (diwakili oleh `sample_log.xes`).
  2. Pada pengujian GUI, uji otomatis dijalankan pada platform Qt `offscreen` serta smoke launch singkat jendela desktop native (`MainWindow.show()`); interaksi mouse/klik pengguna penuh (zoom wheel, drag pan, file dialog manual) perlu dilakukan secara langsung saat demonstrasi video oleh kelompok.
