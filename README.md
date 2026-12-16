# Process Mining Studio — PM4Py Desktop Analyzer

**Aplikasi Desktop Process Mining General-Purpose Berbasis Python, PySide6, dan PM4Py**  
Mendukung analisis event log umum (*Sepsis Cases*, *BPIC17*, maupun log `.xes` / `.xes.gz` standar lainnya), Process Discovery (Alpha Miner & Inductive Miner), Visualisasi Petri Net Interaktif, Pemeriksaan Soundness, Evaluasi Empat Dimensi Kualitas Model, serta rangkaian latihan BPIC17 Tahap 1.

---

## 1. Fitur Utama

### A. Fitur Umum & Tahap 2 (General-Purpose Process Mining)
- **F01 / F08 — Impor & Status Event Log:**
  - Mengimpor file `.xes` dan `.xes.gz` menggunakan `pm4py.read_xes()` di *background thread* agar antarmuka tetap responsif.
  - Memvalidasi atribut wajib (`case:concept:name`, `concept:name`, `time:timestamp`) termasuk penolakan nilai kosong/`NaN`/spasi, serta mendeteksi atribut opsional (`lifecycle:transition`, `org:resource`) tanpa menggagalkan fitur discovery bila atribut opsional tidak tersedia.
  - Menampilkan ringkasan dinamis: nama berkas aktif, status impor, jumlah unique case, jumlah event, jumlah & daftar aktivitas unik, seluruh atribut log, pemetaan atribut utama, rentang timestamp UTC, fingerprint SHA-256, dan versi PM4Py.
- **F02 — Event Log Overview:**
  - Menampilkan total case, total event, jumlah aktivitas unik, rentang waktu UTC, rata-rata *cycle time* (hari), tabel frekuensi aktivitas, dan tabel daftar case lengkap dengan pencarian instan serta *double-click* menuju *Case Explorer*.
- **F09 — Process Discovery:**
  - **Alpha Miner:** `pm4py.discover_petri_net_alpha(log)` dengan pengaturan default.
  - **Inductive Miner:** `pm4py.discover_petri_net_inductive(log, noise_threshold=0.0)` dengan baseline `noise_threshold = 0.0`.
  - Menggunakan adapter deterministik (`core/pm4py_adapter.py`) sehingga kedua algoritma memproses event log, urutan event (`position` asli pada timestamp identik), dan preprocessing yang identik.
  - Mengukur waktu eksekusi discovery murni dengan `time.perf_counter()`.
- **F10 — Visualisasi Petri Net Interaktif:**
  - Rendering model Petri net asli PM4Py menggunakan Graphviz (`pm4py.save_vis_petri_net`) ke vektor **SVG** (prioritas utama) dan **PNG**.
  - Terintegrasi langsung di dalam aplikasi desktop melalui `PetriNetViewer` (`QGraphicsView` + `QGraphicsSvgItem`) dengan fitur **Zoom In**, **Zoom Out**, **Fit to View**, **Reset Zoom (100%)**, *mouse-wheel zoom*, *drag-pan*, scroll otomatis, legenda Petri net, serta ringkasan jumlah *place*, *transition*, *visible transition*, *silent transition* ($\tau$), *arc*, *initial marking*, dan *final marking*.
- **F11 — Pemeriksaan Correctness (Soundness):**
  - Menggunakan `pm4py.check_soundness(net, im, fm)` dan menangani return bertipe Boolean maupun tuple `(bool, diagnostics)` secara benar.
  - Menampilkan status **Sound**, **Not Sound**, atau **N/A** beserta pesan diagnostik Woflan/penyebab kegagalan tanpa mengubah hasil atau memodifikasi model secara paksa.
- **F12 — Evaluasi Empat Dimensi Kualitas Model:**
  - **Fitness:** `pm4py.fitness_token_based_replay(log, net, im, fm)["log_fitness"]`.
  - **Precision:** `pm4py.precision_token_based_replay(log, net, im, fm)`.
  - **Generalization:** `pm4py.generalization_tbr(log, net, im, fm)`.
  - **Simplicity:** `pm4py.simplicity_petri_net(net, im, fm)`.
  - Setiap metrik memiliki penanganan error independen dan membedakan secara tegas antara nilai `0.0` yang sah dan status `N/A` akibat kegagalan komputasi.
- **Ekspor Eksperimen Tahap 2:**
  - Mengekspor Petri net (**PNG**, **SVG**, **PNML**), ringkasan evaluasi (**CSV**), serta konfigurasi lengkap, metadata discovery, diagnostik, dan hasil evaluasi (**JSON**).

### B. Fitur Preset Latihan BPIC17 (Tahap 1 — F03 s.d. F07)
- **F03 — Exercise 11.7 A–E:** Total unique cases, rata-rata full-trace cycle time, kasus `O_Accepted` (11.7 C), kasus `O_Refused` (11.7 D), dan kasus berujung `O_Cancelled` (11.7 E).
- **F04 — Exercise 11.15:** Kasus dengan `W_Assess Potential Fraud` berstatus `lifecycle:transition == "complete"` minimal 2 kali.
- **F05 — Exercise 11.18:** Kasus dengan `W_Assess Potential Fraud` berstatus `complete` minimal 2 kali oleh `org:resource` yang sama dan teridentifikasi.
- **F06 — Exercise 11.22:** Deteksi pola *eventually follows* `O_Cancelled` mendahului `O_Accepted`.
- **F07 — Case Explorer & CSV Export:** Penelusuran trace kronologis per case dengan penyorotan baris pembukti (kuning) dan ekspor CSV ringkasan serta daftar case.
- *Catatan General-Purpose:* Panel 11.7, 11.15 & 11.18, serta 11.22 ditandai sebagai **[Preset BPIC17]**; bila log lain (mis. Sepsis) dimuat, aplikasi tetap berjalan normal dan menampilkan penjelasan bahwa aktivitas preset BPIC17 tidak terdapat pada log aktif.

### C. Fitur UAS BPIC2012 & Process Variants (General + UAS)
- **Process Variants (`General Analysis -> Process Variants`):** Menghitung seluruh variasi urutan aktivitas lengkap per case, persentase, persentase kumulatif, drill-down ke Case Explorer, serta ekspor CSV.
- **Bagian A — Event Log Filtering & Analysis (`A.1` s.d. `A.7`):**
  - `A.1` Activity prefix `A_` + tombol **Save BPIC2012_A.xes** beserta validasi round-trip XES.
  - `A.2` Lifecycle `COMPLETE` + daftar aktivitas yang hilang.
  - `A.3` Case attribute `AMOUNT_REQ` `[10000, 20000]` inklusif + persentase `A_APPROVED`.
  - `A.4` Case mengandung `A_APPROVED` (full trace) + daftar case ID tanpa `O_ACCEPTED`.
  - `A.5` Start (`A_SUBMITTED`) & End (`A_DECLINED`) pada `BPIC2012_A.xes` + jumlah case `A_PREACCEPTED`.
  - `A.6` Time filtering November 2011 berdasarkan **zona waktu asli** XML XES + jumlah case dengan event setelah November 2011.
  - `A.7` Top 5 process variant + persentase `A_DECLINED`.
- **Bagian B — Process Model Discovery:** Menjalankan **Alpha Miner**, **Heuristics Miner**, dan **Inductive Miner** pada `BPIC2012_A.xes`, tabel perbandingan struktur, visualisasi Petri Net dengan highlight `A_APPROVED`, `A_REGISTERED`, `A_ACTIVATED`, serta analisis hubungan struktural & reachability terbatas.
- **Bagian C — Process Model Quality Comparison:** Tabel perbandingan `Soundness`, `Fitness`, `Precision`, `Generalization`, dan `Simplicity` (4 desimal di UI, presisi penuh pada ekspor CSV/JSON) serta interpretasi trade-off dinamis.

---

## 2. Arsitektur Proyek

```text
Projek-Penambangan-Data/
├── main.py                              # Titik masuk aplikasi desktop
├── requirements.txt                     # Daftar dependency Python
├── run_tests.py                         # Test runner otomatis (--unit atau full)
├── pytest.ini                           # Konfigurasi pytest
├── core/
│   ├── log_loader.py                    # F01/F08: Impor XES/XES.GZ, validasi, LogData
│   ├── pm4py_adapter.py                 # Adapter deterministik LogData -> PM4Py DataFrame
│   ├── overview.py                      # F02: Statistika deskriptif log
│   ├── cycle_time.py                    # F02/F03: Perhitungan cycle time per case (hari)
│   ├── lifecycle.py                     # F04/F05: Inspeksi lifecycle & resource
│   ├── exercise_117.py                  # F03: Logika Exercise 11.7 A–E
│   ├── exercise_1115.py                 # F04: Logika Exercise 11.15
│   ├── exercise_1118.py                 # F05: Logika Exercise 11.18
│   ├── exercise_1122.py                 # F06: Logika Exercise 11.22
│   ├── process_discovery.py             # F09: Alpha Miner & Inductive Miner via PM4Py
│   ├── petri_visualizer.py              # F10: Graphviz detection & render SVG/PNG/PNML
│   └── model_evaluation.py              # F11/F12: Soundness & 4 metrik kualitas PM4Py
├── gui/
│   ├── main_window.py                   # Navigasi terstruktur, state/provenance manager
│   ├── panel_base.py                    # Base class panel analisis
│   ├── panel_dataset.py                 # Panel Dataset & Status (F01/F08)
│   ├── panel_overview.py                # Panel Overview (F02)
│   ├── panel_discovery.py               # Panel Process Discovery & Evaluasi (F09–F12)
│   ├── petri_net_viewer.py              # Viewer Petri net interaktif (zoom/fit/pan/legenda)
│   ├── panel_117.py                     # Panel BPIC17 Exercise 11.7
│   ├── panel_1115_1118.py               # Panel BPIC17 Exercise 11.15 & 11.18
│   ├── panel_1122.py                    # Panel BPIC17 Exercise 11.22
│   ├── case_explorer.py                 # Case Explorer & highlight trace
│   ├── panel_export.py                  # Panel Export Tahap 1 & Tahap 2
│   ├── widgets.py                       # PandasModel, SearchableTable, MetricCard
│   └── workers.py                       # Worker thread & shutdown aman
├── utils/
│   ├── csv_export.py                    # Ekspor CSV Tahap 1
│   ├── experiment_export.py             # Ekspor PNG/SVG/PNML/CSV/JSON Tahap 2
│   └── versions.py                      # Informasi versi Python, library & Graphviz
├── sample_data/
│   ├── sample_log.xes                   # Log sintetis edge case BPIC17 (10 case, 23 event)
│   ├── general_hospital_log.xes         # Log sintetis general-purpose non-BPIC17 (4 case, 16 event)
│   ├── Sepsis Cases - Event Log.xes.gz  # Dataset resmi Exercise 11.10 (4TU.ResearchData)
│   └── sepsis_readme.txt                # Dokumentasi asli dataset Sepsis
├── results/                             # Artefak ekspor aktual eksperimen Sepsis
├── tests/                               # Rangkaian pengujian unit & GUI offscreen
├── tools/                               # Skrip eksperimen & pengambilan screenshot
└── docs/                                # Dokumentasi lengkap Tahap 1 & Tahap 2
```

---

## 3. Persyaratan Sistem & Instalasi

### Dependensi Python (`requirements.txt`)
- `Python` 3.10–3.12 (diuji pada **Python 3.11.9**)
- `pm4py >= 2.7` (diuji pada **2.7.23.15**)
- `PySide6 >= 6.6` (diuji pada **6.12.0**)
- `pandas >= 2.0` (diuji pada **3.0.6**)
- `numpy >= 1.26` (diuji pada **2.4.6**)
- `graphviz >= 0.20` (diuji pada **0.21**)
- `pytest >= 7.4` (diuji pada **9.2.0**)

### Langkah Instalasi

1. Buat virtual environment:
   ```powershell
   python -m venv venv
   ```
2. Aktifkan virtual environment (Windows PowerShell):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   *(Linux / macOS: `source venv/bin/activate`)*
3. Instal seluruh dependensi Python:
   ```powershell
   python -m pip install -r requirements.txt
   ```
4. **Pasang Graphviz Sistem (Wajib untuk Visualisasi Petri Net):**
   Paket pip `graphviz` hanya menyediakan antarmuka Python; executable sistem `dot` harus terpasang terpisah:
   - **Windows:** `winget install Graphviz.Graphviz` atau unduh installer resmi di `https://graphviz.org/download/`, lalu pastikan `C:\Program Files\Graphviz\bin` ada di `PATH` sistem.
   - **Linux (Ubuntu/Debian):** `sudo apt-get install graphviz`
   - **macOS:** `brew install graphviz`
   - Verifikasi instalasi melalui terminal:
     ```powershell
     dot -V
     ```
   *(Aplikasi juga otomatis memeriksa lokasi instalasi umum Windows apabila `dot` belum terdaftar di `PATH`.)*

---

## 4. Panduan Penggunaan Aplikasi

### Menjalankan Aplikasi Desktop
```powershell
python main.py
```

### Alur Kerja Eksperimen Sepsis (Exercise 11.10)
1. **Import Sepsis Log:**
   - Pada menu **Dataset & Status**, klik **Pilih file .xes / .xes.gz...** (atau `File -> Buka file XES / XES.GZ...`).
   - Pilih `sample_data/Sepsis Cases - Event Log.xes.gz` (dataset resmi dari `https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639` / `http://tinyurl.com/SepsisLog`).
   - Periksa ringkasan: jumlah case (`1.050`), jumlah event (`15.214`), jumlah aktivitas unik (`16`), rentang timestamp, pemetaan atribut, status `lifecycle:transition` / `org:resource`, dan versi PM4Py.
2. **Menjalankan Alpha Miner:**
   - Buka menu **Process Discovery & Evaluation**.
   - Pilih **Alpha Miner (default)** lalu klik **Run Discovery**.
   - Amati waktu discovery, struktur Petri net, *Initial/Final Marking*, dan gambar Petri net pada **Petri Net Viewer** (gunakan **Zoom In**, **Zoom Out**, **Fit to View**, **Reset Zoom**).
   - Klik **Check Soundness & Evaluate Model** untuk melihat status soundness dan nilai **Fitness** (`log_fitness`), **Precision**, **Generalization**, dan **Simplicity** beserta diagnostik dan interpretasi aktual.
3. **Menjalankan Inductive Miner:**
   - Pilih **Inductive Miner (noise_threshold=0.0)** pada dropdown algoritma (model lama otomatis dibersihkan agar hasil tidak tertukar).
   - Klik **Run Discovery**, tinjau visualisasi Petri net dan *silent transitions* ($\tau$), lalu klik **Check Soundness & Evaluate Model**.
4. **Ekspor Hasil:**
   - Gunakan tombol ekspor pada panel discovery atau menu **Export** untuk menyimpan gambar **PNG** / **SVG**, model **PNML**, ringkasan evaluasi **CSV**, dan laporan konfigurasi **JSON**.

---

## 5. Pengujian Otomatis (*Automated Testing*)

```powershell
# Pemeriksaan sintaks seluruh modul Python
python -m compileall core gui utils

# Menjalankan hanya unit test logika bisnis (tanpa GUI)
python run_tests.py --unit

# Menjalankan seluruh pengujian (Unit Test + GUI Offscreen Test)
python run_tests.py

# Menjalankan langsung via pytest
python -m pytest -v
```

---

## 6. Troubleshooting Error Umum

| Masalah | Penyebab | Solusi |
|---|---|---|
| Visualisasi Petri net menampilkan pesan *executable Graphviz `dot` tidak ditemukan* | Graphviz sistem belum terpasang atau tidak ada di `PATH` | Pasang Graphviz (`winget install Graphviz.Graphviz`), pastikan `dot -V` berhasil di terminal, lalu jalankan ulang aplikasi. Model discovery dan evaluasi tetap dapat dijalankan meskipun rendering gagal. |
| Impor gagal dengan pesan *case ID / aktivitas kosong* atau *time:timestamp tidak valid* | File XES memiliki atribut wajib bernilai kosong/spasi atau format tanggal tidak standar | Periksa tag `concept:name` dan `time:timestamp` pada event log sumber. Log sebelumnya (jika ada) tetap aktif dan tidak ditimpa. |
| Status Soundness menampilkan **N/A** (timeout Woflan) pada model paralel besar | `pm4py.check_soundness` (Woflan) membangun graf ketercapaian yang dapat mengalami *state-space explosion* pada Petri net dengan banyak transisi paralel/silent | Perilaku ini normal dan ditangani aman dengan batas waktu 25 detik agar aplikasi tidak hang. Keempat metrik kualitas lain tetap dihitung secara independen. |
| Nilai metrik pada panel **Exercise 11.7 C–E / 11.15 / 11.18 / 11.22** bernilai 0 pada log Sepsis | Latihan tersebut merupakan preset khusus aktivitas BPIC17 (`O_Accepted`, `O_Refused`, `O_Cancelled`, `W_Assess Potential Fraud`) | Gunakan menu **Event Log Overview** dan **Process Discovery & Evaluation** untuk analisis general-purpose pada dataset Sepsis atau log umum lainnya. |
