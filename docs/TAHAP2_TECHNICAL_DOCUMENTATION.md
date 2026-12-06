# Dokumentasi Teknis Arsitektur Tahap 2 (`TAHAP2_TECHNICAL_DOCUMENTATION.md`)

**Aplikasi:** Process Mining Studio — PM4Py Desktop Analyzer  
**Teknologi:** Python 3.11.9, PySide6 6.12.0, PM4Py 2.7.23.15, pandas 3.0.6, numpy 2.4.6, Graphviz

---

## 1. Arsitektur Modular & Separation of Concerns

Aplikasi memisahkan secara tegas antara **lapisan logika inti (`core/`)**, **lapisan antarmuka desktop (`gui/`)**, dan **utilitas ekspor/lingkungan (`utils/`)**, serta memisahkan data hasil latihan BPIC17 Tahap 1 (`MainWindow.results`) dari artefak eksperimen Process Discovery Tahap 2 (`DiscoveryPanel.discovery` & `DiscoveryPanel.evaluation`).

```text
Projek-Penambangan-Data/
├── main.py                      # Entry point aplikasi desktop PySide6
├── core/
│   ├── log_loader.py            # F01/F08: Impor XES/XES.GZ via PM4Py, validasi wajib/opsional, LogData + fingerprint
│   ├── pm4py_adapter.py         # Adapter deterministik LogData -> PreparedPM4PyLog (tanpa mutasi in-place)
│   ├── overview.py              # F02: Statistika deskriptif general-purpose
│   ├── cycle_time.py            # F02/F03: Perhitungan cycle time full trace (hari)
│   ├── lifecycle.py             # F04/F05: Inspeksi lifecycle:transition & org:resource
│   ├── exercise_117.py          # F03: Preset BPIC17 Exercise 11.7 A–E
│   ├── exercise_1115.py         # F04: Preset BPIC17 Exercise 11.15
│   ├── exercise_1118.py         # F05: Preset BPIC17 Exercise 11.18
│   ├── exercise_1122.py         # F06: Preset BPIC17 Exercise 11.22
│   ├── process_discovery.py     # F09: Alpha Miner (default) & Inductive Miner (noise_threshold=0.0)
│   ├── petri_visualizer.py      # F10: Deteksi Graphviz dot, render SVG/PNG via pm4py.save_vis_petri_net, ekspor PNML
│   └── model_evaluation.py      # F11/F12: check_soundness + fitness/precision/generalization/simplicity PM4Py
├── gui/
│   ├── main_window.py           # Navigasi terstruktur berbasis widget mapping & provenance log_generation_id
│   ├── panel_dataset.py         # F01/F08: Dataset & Status (aktivitas unik, rentang waktu, pemetaan atribut, PM4Py)
│   ├── panel_overview.py        # F02: Overview statistik + tabel frekuensi & durasi case
│   ├── panel_discovery.py       # F09–F12: Panel Process Discovery, Petri Net Viewer, Soundness & Evaluasi Kualitas
│   ├── petri_net_viewer.py      # F10: QGraphicsView + QGraphicsSvgItem (zoom, fit, reset, drag-pan, legenda)
│   ├── panel_117.py             # GUI Preset BPIC17 11.7 A–E + catatan general-purpose
│   ├── panel_1115_1118.py       # GUI Preset BPIC17 11.15 & 11.18 + catatan general-purpose
│   ├── panel_1122.py            # GUI Preset BPIC17 11.22 + catatan general-purpose
│   ├── case_explorer.py         # F07: Penelusuran trace & highlighting baris pembukti
│   ├── panel_export.py          # F07 & Tahap 2: Ekspor CSV Tahap 1 + PNG/SVG/PNML/CSV/JSON Tahap 2
│   ├── widgets.py               # Komponen tabel PandasModel, SearchableTable, MetricCard
│   └── workers.py               # QThread worker non-blocking, shutdown kooperatif, pelacakan subprocess
└── utils/
    ├── csv_export.py            # Ekspor CSV hasil Tahap 1
    ├── experiment_export.py     # Ekspor PNG, SVG, PNML, CSV evaluasi, JSON eksperimen Tahap 2
    └── versions.py              # Pemeriksa versi Python, pustaka, dan Graphviz dot
```

---

## 2. Alur Data (Data Flow) Tahap 2

1. **Impor & Validasi (`core/log_loader.py`):**
   - `load_log(path)` membaca `.xes` / `.xes.gz` via `pm4py.read_xes()`.
   - `build_log_data(raw, path)` memvalidasi keberadaan dan keterisian (`_is_blank_or_na`) kolom wajib `case:concept:name`, `concept:name`, `time:timestamp`, menormalisasi timestamp ke UTC, menetapkan `position` 1-based per case, serta mendeteksi `lifecycle:transition` dan `org:resource` secara opsional.
   - Menghasilkan `LogData` dengan properti `n_activities`, `activities`, `first_timestamp`, `last_timestamp`, `fingerprint` (SHA-256), dan `attribute_mapping`.
2. **Adaptasi ke PM4Py (`core/pm4py_adapter.py`):**
   - `prepare_pm4py_log(log)` menyalin kolom tanpa memodifikasi `LogData.df` secara *in-place*.
   - Mengurutkan event dengan `mergesort` stabil pada `["case_id", "timestamp", "position"]` dan memanggil `pm4py.format_dataframe(...)`.
3. **Process Discovery (`core/process_discovery.py`):**
   - `discover_petri_net(log, algorithm_key, log_generation_id)` membungkus pemanggilan `pm4py.discover_petri_net_alpha` atau `pm4py.discover_petri_net_inductive(..., noise_threshold=0.0)` menggunakan `time.perf_counter()`.
   - Membaca ringkasan struktur (`PetriNetSummary`) langsung dari `net.places`, `net.transitions` (membedakan visible vs. silent/`label is None`), `net.arcs`, `initial_marking`, dan `final_marking`.
4. **Visualisasi Petri Net (`core/petri_visualizer.py` & `gui/petri_net_viewer.py`):**
   - `detect_graphviz_status()` memeriksa paket Python `graphviz` dan executable `dot` secara terpisah (termasuk direktori standar Windows/macOS/Linux seperti `C:\Program Files\Graphviz\bin` dan `C:\Program Files (x86)\Disco\dot`).
   - `render_petri_net()` memanggil `pm4py.save_vis_petri_net(..., svg_path, rankdir="LR")` untuk menghasilkan SVG vektor resmi PM4Py.
   - `PetriNetViewer` menampilkan SVG via `QGraphicsSvgItem` di dalam `QGraphicsView` dengan kontrol zoom in/out, fit to view, reset zoom, mouse-wheel zoom, drag-pan, dan legenda.
   - Untuk ekspor PNG (`save_petri_net_image`), jika `dot` lokal tidak memiliki plugin `-Tpng` (seperti distribusi minimal tertentu), sistem tetap memakai hasil SVG resmi PM4Py lalu merasterisasinya ke PNG resolusi tinggi melalui `QSvgRenderer`.
5. **Pemeriksaan Soundness & Kualitas (`core/model_evaluation.py`):**
   - `parse_soundness_return()` mengekstrak elemen Boolean pertama dari return tuple `(bool, dict)` milik `pm4py.check_soundness(net, im, fm)` (tidak pernah memanggil `bool(tuple)`).
   - Untuk net berukuran besar (`places > 15` atau `transitions > 25`), `evaluate_soundness()` menjalankan `pm4py.check_soundness` di dalam subprocess dengan batas waktu (`timeout_s=25.0`). Apabila Woflan mengalami ledakan ruang keadaan dan melampaui batas waktu, proses anak dihentikan bersih dan status dikembalikan sebagai `N/A` beserta alasan teknisnya.
   - Keempat dimensi kualitas (`fitness_token_based_replay["log_fitness"]`, `precision_token_based_replay`, `generalization_tbr`, `simplicity_petri_net`) masing-masing dibungkus blok `try/except` independen, memvalidasi `math.isfinite()`, dan membedakan secara tegas nilai `0.0` yang sah dari kegagalan `N/A`.

---

## 3. Concurrency, State Management & Provenance

- **State Machine pada `DiscoveryPanel`:**
  `No Log` -> `Log Ready` -> `Discovering` -> `Discovery Completed` -> `Evaluating` -> `Evaluation Completed` / `Partial Failure` / `Failed`.
- **Proteksi Race Condition & Stale Worker:**
  - `MainWindow._log_generation_id` bertambah setiap kali dataset baru berhasil dimuat.
  - Setiap eksekusi discovery memiliki `run_id` unik (`run-<hex>`).
  - Callback worker (`_on_discovery_done`, `_on_evaluation_done`) memverifikasi `(gen_id == self._log_generation_id)` dan `run_id` sebelum memperbarui UI.
  - Tombol `Run Discovery` dan `Check Soundness & Evaluate Model` dinonaktifkan selama `_busy == True` sehingga mencegah double-click dan eksekusi paralel dua algoritma.
  - Pergantian dataset, pergantian algoritma, atau `Reset Model` langsung membatalkan/membersihkan model dan hasil evaluasi sebelumnya.
  - `gui/workers.py::shutdown_tasks()` menggunakan `requestInterruption()` kooperatif dan `terminate_registered_subprocesses()` tanpa memanggil `QThread.terminate()`.
