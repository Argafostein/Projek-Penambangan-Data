# Catatan Revisi Tahap 1 & Transisi General-Purpose (`TAHAP2_REVISION_LOG.md`)

**Proyek:** Process Mining Studio — PM4Py Desktop Analyzer (Pengembangan Tahap 1 -> Tahap 2)  
**Dokumen Acuan:** `Instruksi_Proyek_Tahap_2_Sepsis_PM4Py-2.pdf`

---

## 1. Status Masukan Diskusi Kelas

> **Transparansi Audit:**  
> Di dalam repositori workspace ini tidak tersimpan berkas notulensi atau catatan tertulis masukan diskusi kelas dari dosen.  
> Oleh karena itu, seluruh perbaikan pada dokumen ini dipisahkan secara tegas menjadi:
> 1. **Perbaikan berdasarkan ketentuan resmi PDF Tahap 2** (prasyarat revisi Tahap 1 & transisi general-purpose).
> 2. **Perbaikan berdasarkan hasil audit teknis source code Tahap 1**.
> 3. **Butir masukan diskusi kelas spesifik (jika ada tambahan lisan di kelas)** yang perlu dikonfirmasi kembali oleh anggota kelompok sebelum presentasi.

---

## 2. Kondisi Sebelum Revisi (Audit Baseline Tahap 1)

Saat audit awal dilakukan terhadap kode Tahap 1 (baseline commit `cf08f31`):
1. **Identitas Aplikasi Masih Spesifik BPIC17:**
   - `main.py` (`app.setApplicationName`) dan `gui/main_window.py` (`setWindowTitle`, dialog *About*) masih menggunakan nama **"BPIC17 Event Log Analyzer - Tahap 1"**.
   - `README.md` dan dokumen lama masih memposisikan aplikasi khusus untuk BPIC17.
2. **Navigasi Halaman Bergantung Indeks Numerik Hard-Coded:**
   - `gui/main_window.py` menggunakan `self.nav.setCurrentRow(5)` di `open_in_explorer()` dan `self.nav.setCurrentRow(1)` di `_on_loaded()`. Penambahan menu Tahap 2 atau header grup di sidebar navigasi akan langsung merusak navigasi Case Explorer.
3. **Validasi String Kosong/Whitespace pada Atribut Wajib XES:**
   - `core/log_loader.py` hanya memeriksa `.isna()` pada `case_id` dan `activity`, sehingga nilai kosong/spasi (`""` atau `"   "`) pada `case:concept:name` maupun `concept:name` lolos menjadi string valid setelah `.astype(str)`.
   - Pesan kesalahan ekstensi file hanya menyebut `.xes`, padahal `.xes.gz` juga diterima.
4. **Ringkasan Log F08 & Adapter PM4Py Belum Tersedia:**
   - `gui/panel_dataset.py` belum menampilkan jumlah aktivitas unik, daftar aktivitas unik, rentang timestamp UTC, pemetaan atribut XES, versi PM4Py, serta fingerprint log.
   - Belum tersedia adapter deterministik untuk mengonversi `LogData` (kolom internal `case_id`, `activity`, `timestamp`, `position`) ke format PM4Py tanpa mengubah DataFrame Tahap 1 secara *in-place*.
5. **Pemisahan Fitur Umum vs. Preset Latihan BPIC17:**
   - Panel latihan BPIC17 (`gui/panel_117.py`, `gui/panel_1115_1118.py`, `gui/panel_1122.py`) belum memberikan penjelasan eksplisit saat pengguna memuat log non-BPIC17 (mis. Sepsis) yang tidak memiliki aktivitas `O_Accepted`, `O_Refused`, `O_Cancelled`, atau `W_Assess Potential Fraud`.
6. **Keamanan Shutdown Thread Worker:**
   - `gui/workers.py` memanggil `QThread.terminate()` saat timeout penutupan aplikasi, yang berisiko menghentikan thread secara tidak aman.
7. **Status Dependency Graphviz:**
   - Paket Python `graphviz` atau executable sistem `dot` belum diperiksa secara terpisah di aplikasi maupun tercantum pada `requirements.txt`.

---

## 3. Perubahan yang Dilakukan & Alasan Teknis

| No | Area / Masalah | Perubahan yang Dilakukan | File yang Dimodifikasi / Ditambahkan | Alasan Perubahan |
|---|---|---|---|---|
| 1 | Identitas aplikasi general-purpose | Mengubah judul jendela, nama aplikasi, dialog *About*, serta struktur dokumentasi menjadi **Process Mining Studio — PM4Py Desktop Analyzer**. | `main.py`, `gui/main_window.py`, `README.md` | Memenuhi arahan PDF Tahap 2 agar aplikasi berfungsi sebagai tool process mining general-purpose untuk BPIC17, Sepsis, maupun log XES umum lainnya. |
| 2 | Navigasi sidebar terstruktur & bebas indeks hard-coded | Mengganti `setCurrentRow(5)` / `setCurrentRow(1)` dengan pemetaan widget (`show_page(widget)`) dan menyusun grup menu *General Analysis*, *BPIC17 Exercises*, dan *Utilities*. | `gui/main_window.py`, `tools/capture_screenshots.py` | Mencegah bug salah halaman saat panel *Process Discovery & Evaluation* ditambahkan ke navigasi. |
| 3 | Validasi atribut wajib & dukungan `.xes.gz` + properti log F08 | Menambahkan `_is_blank_or_na()` untuk menolak `case_id`/`activity` kosong atau spasi, memperbarui pesan error `.xes`/`.xes.gz`, serta menambahkan properti `n_activities`, `activities`, `first_timestamp`, `last_timestamp`, `fingerprint`, dan `attribute_mapping` pada `LogData`. | `core/log_loader.py` | Memenuhi seluruh validasi impor F08 tanpa memutus kompatibilitas struktur `LogData.df` bagi seluruh fitur F01–F07. |
| 4 | Peningkatan tampilan Dataset & Overview | Menampilkan kartu `Jumlah aktivitas unik`, `Rentang timestamp (UTC)`, `Versi PM4Py`, `Daftar aktivitas unik`, pemetaan atribut, dan SHA-256 fingerprint. | `gui/panel_dataset.py`, `gui/panel_overview.py`, `core/overview.py`, `utils/versions.py` | Memenuhi transparansi konfigurasi & ringkasan log aktif F08 di GUI. |
| 5 | Pemisahan fitur umum dan preset BPIC17 | Menambahkan label `[Preset BPIC17]` dan banner informatif dinamis bila log aktif tidak memuat aktivitas atau atribut opsional BPIC17. | `gui/panel_117.py`, `gui/panel_1115_1118.py`, `gui/panel_1122.py` | Menghindari kesalahpahaman hasil 0 case ketika log Sepsis atau log umum lain dimuat ke panel latihan BPIC17. |
| 6 | Adapter PM4Py deterministik tanpa mutasi in-place | Membuat adapter reusable yang mengonversi `LogData` secara deterministik (`mergesort` pada `case_id`, `timestamp`, `position`) melalui `pm4py.format_dataframe()`. | `core/pm4py_adapter.py` | Memastikan Alpha Miner dan Inductive Miner menerima event log dan urutan event yang identik tanpa memengaruhi modul Tahap 1. |
| 7 | Shutdown worker yang aman tanpa `QThread.terminate()` | Mengganti `QThread.terminate()` dengan `requestInterruption()` kooperatif serta pelacakan subprocess anak (`register_subprocess` / `terminate_registered_subprocesses`). | `gui/workers.py` | Mencegah crash saat jendela ditutup ketika proses berat berjalan. |
| 8 | Pelacakan provenance & state guard | Menambahkan `log_generation_id`, `run_id`, dan validasi callback pada `MainWindow` & `DiscoveryPanel` agar double-click, pergantian dataset/algoritma, dan callback worker usang tidak mencemari hasil. | `gui/main_window.py`, `gui/panel_discovery.py` | Menjaga integritas data dan mencegah hasil dataset/algoritma lama tampil sebagai hasil baru. |

---

## 4. Bukti Pengujian Ulang & Status Setelah Revisi

1. **Baseline Test Tahap 1 (sebelum perubahan):** `python run_tests.py` → **39 passed, 0 failed, 0 skipped**.
2. **Regression Test Tahap 1 + Test Suite Tahap 2 (setelah perubahan):**
   - `python -m compileall -q core gui utils main.py run_tests.py` → selesai tanpa error sintaks.
   - `python run_tests.py --unit` → **52 passed, 0 failed, 0 skipped** (mencakup seluruh 36 unit test Tahap 1 + 16 unit test baru Tahap 2).
   - `python run_tests.py` → **57 passed, 0 failed, 0 skipped** (mencakup seluruh 39 test Tahap 1 + 18 test baru Tahap 2 termasuk integrasi GUI offscreen).
3. **Validasi Lintas Dataset:**
   - `sample_data/sample_log.xes` (BPIC17 edge cases): seluruh perhitungan F01–F07 tetap menghasilkan nilai identik dengan Tahap 1.
   - `sample_data/general_hospital_log.xes` (non-BPIC17, non-Sepsis): seluruh fitur umum (Import, Overview, Process Discovery, Petri Net Viewer, Soundness, 4 Metrik, Export) berjalan tanpa ketergantungan nama aktivitas BPIC17.
   - `sample_data/Sepsis Cases - Event Log.xes.gz` (dataset resmi Sepsis): diimpor dan diproses penuh untuk Alpha Miner dan Inductive Miner.
4. **Catatan Konfirmasi Kelas:** Tidak ada catatan masukan diskusi kelas spesifik di repositori; tim perlu mengonfirmasi apakah terdapat masukan tambahan lisan saat sesi diskusi kelas Tahap 1 sebelum rekaman demo.
