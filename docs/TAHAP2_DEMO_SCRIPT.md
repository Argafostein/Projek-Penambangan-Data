# Skenario Demonstrasi & Panduan Video Tahap 2 (`TAHAP2_DEMO_SCRIPT.md`)

**Aplikasi:** Process Mining Studio — PM4Py Desktop Analyzer  
**Acuan:** `Instruksi_Proyek_Tahap_2_Sepsis_PM4Py-2.pdf` Bagian 6 (Demonstrasi, Pengumpulan, dan Luaran)

---

## 1. Ketentuan Teknis Video Demonstrasi

- **Platform & Visibilitas:** Unggah ke YouTube dengan status **Public** atau **Unlisted** (BUKAN Private) agar dapat dibuka dosen tanpa izin tambahan.
- **Ketentuan On Camera:** Seluruh anggota kelompok (4 mahasiswa) wajib memperlihatkan wajah dengan jelas di dalam video, berpakaian rapi dan sopan, serta menyampaikan bagiannya masing-masing secara langsung saat mendemonstrasikan aplikasi yang berjalan (bukan sekadar slide atau kumpulan tangkapan layar).
- **Kesesuaian Data:** Seluruh angka yang disebutkan saat demo harus dibaca langsung dari antarmuka aplikasi yang sedang dijalankan, tanpa mengarang angka.

---

## 2. Pembagian Peran Demonstrasi (4 Anggota)

> **Catatan Placeholder Identitas:** Pada dokumentasi Tahap 1 tercatat 3 nama anggota (`Ida Bagus`, `Arga`, `Lintang`), sedangkan instruksi Tahap 2 menyebutkan kelompok terdiri atas 4 mahasiswa. Gunakan placeholder `[Anggota 4 - Nama / NIM]` atau sesuaikan daftar anggota sebelum pengumpulan sesuai anggota resmi kelompok di Kulon.

| Pembicara | Anggota (Placeholder NIM) | Bagian Demonstrasi |
|---|---|---|
| **Pembicara 1** | **Ida Bagus** (`[NIM Anggota 1]`) | Pembukaan, penjelasan revisi Tahap 1 -> arsitektur general-purpose, verifikasi singkat fitur Tahap 1 (`sample_log.xes`: Overview, 11.22, Case Explorer, CSV Export), serta impor **Sepsis Cases Event Log** (`Sepsis Cases - Event Log.xes.gz`) melalui GUI + ringkasan data & pemetaan atribut (F08). |
| **Pembicara 2** | **Arga** (`[NIM Anggota 2]`) | Konfigurasi & eksekusi **Alpha Miner** (pengaturan default) pada Sepsis Log melalui panel *Process Discovery & Model Evaluation*, penjelasan waktu discovery, pembacaan struktur Petri net & initial/final marking, demonstrasi zoom/fit pada **Petri Net Viewer**, serta pemeriksaan **Soundness** Alpha Miner (F09, F10, F11). |
| **Pembicara 3** | **Lintang** (`[NIM Anggota 3]`) | Pembacaan & interpretasi empat dimensi kualitas **Alpha Miner** (`Fitness`, `Precision`, `Generalization`, `Simplicity`), kemudian menjalankan **Inductive Miner** (`noise_threshold = 0.0`) pada log Sepsis yang sama, menampilkan Petri net & marking-nya, serta menjalankan pemeriksaan soundness & empat metrik Inductive Miner (F09–F12). |
| **Pembicara 4** | **`[Nama Anggota 4]`** (`[NIM Anggota 4]`) | Penjelasan interpretasi hasil **Inductive Miner**, perbandingan trade-off antara Alpha Miner dan Inductive Miner (fitness vs. precision vs. simplicity & status soundness/N/A), demonstrasi ekspor artefak eksperimen (PNG/SVG/PNML/CSV/JSON), serta penunjukan dokumentasi & repositori proyek. |

---

## 3. Urutan Langkah Demonstrasi di Aplikasi (14 Langkah Sesuai Instruksi Dosen)

1. **Peluncuran Aplikasi:** Jalankan `python main.py` dari terminal pada root repositori. Tunjukkan judul aplikasi general-purpose dan menu terstruktur (*General Analysis*, *BPIC17 Exercises*, *Utilities*).
2. **Revisi Tahap 1 & Pembuktian Fitur Lama:**
   - Buka *Dataset & Status* -> pilih `sample_data/sample_log.xes`.
   - Tunjukkan `Overview` (10 case, 23 event, 6 aktivitas), jalankan singkat salah satu latihan BPIC17 (mis. `Exercise 11.7` atau `11.22`), buka `Case Explorer` untuk menunjukkan highlight baris bukti, dan tunjukkan catatan `[Preset BPIC17]`.
3. **Impor Sepsis Cases Event Log melalui GUI:**
   - Klik *Pilih file .xes / .xes.gz...* (atau `File -> Buka file XES / XES.GZ...`) dan pilih `sample_data/Sepsis Cases - Event Log.xes.gz`.
4. **Ringkasan Data & Konfigurasi Sepsis (F08):**
   - Pada *Dataset & Status*, tunjukkan: 1.050 unique case, 15.214 event, 16 aktivitas unik, status `lifecycle:transition` (terdeteksi) dan `org:resource` (tidak ada — dan jelaskan mengapa discovery tetap berjalan), rentang timestamp UTC, pemetaan atribut utama, serta versi PM4Py.
   - Buka *Event Log Overview* untuk melihat frekuensi 16 aktivitas Sepsis dan daftar case.
5. **Jalankan Alpha Miner (F09):**
   - Pindah ke menu *Process Discovery & Model Evaluation*.
   - Tunjukkan fingerprint log & jumlah case/event (full log: 1.050 case, 15.214 event).
   - Pilih `Alpha Miner (default)` -> klik **Run Discovery**.
6. **Tampilkan Petri Net & Marking Alpha Miner (F10):**
   - Tunjukkan waktu discovery (detik), jumlah place, transition, arc, serta teks *Initial Marking* dan *Final Marking*.
   - Demonstrasikan **Zoom In**, **Zoom Out**, **Fit to View**, **Reset Zoom**, pan/drag, serta tunjukkan legenda Petri net.
7. **Jalankan Soundness & Empat Metrik Alpha Miner (F11 & F12):**
   - Klik **Check Soundness & Evaluate Model**.
   - Tunjukkan kartu `Soundness` (Not Sound) serta empat kartu metrik: `Fitness (log_fitness)`, `Precision`, `Generalization`, dan `Simplicity`.
8. **Jelaskan Hasil Alpha Miner:**
   - Buka tab *Diagnostik & Interpretasi Evaluasi* dan jelaskan makna status `Not Sound` serta trade-off nilai metrik Alpha Miner pada log Sepsis yang kompleks/bervariasi.
9. **Jalankan Inductive Miner (`noise_threshold = 0.0`) (F09):**
   - Pada dropdown *Algoritma*, pilih `Inductive Miner (noise_threshold=0.0)` (tunjukkan bahwa model lama dibersihkan agar tidak tertukar).
   - Verifikasi fingerprint log tetap identik -> klik **Run Discovery**.
10. **Tampilkan Petri Net & Marking Inductive Miner (F10):**
    - Tunjukkan waktu discovery, peningkatan jumlah place/transition/silent transition ($\tau$)/arc, serta Initial/Final Marking, lalu perbesar bagian Petri net dengan kontrol zoom viewer.
11. **Jalankan Soundness & Empat Metrik Inductive Miner (F11 & F12):**
    - Klik **Check Soundness & Evaluate Model**.
    - Tunjukkan hasil keempat metrik serta status `Soundness` (bila melebihi batas waktu Woflan akibat ledakan ruang keadaan pada net paralel besar, jelaskan secara transparan bahwa status `N/A` beserta penyebabnya ditampilkan oleh sistem tanpa mengganti nilai menjadi 0 atau memalsukan hasil).
12. **Jelaskan Hasil Inductive Miner:**
    - Jelaskan mengapa `Fitness (log_fitness)` mencapai 1.0000 pada `noise_threshold=0.0`, beserta nilai `Precision`, `Generalization`, dan `Simplicity` aktual.
13. **Jelaskan Trade-off Kedua Algoritma:**
    - Bandingkan secara konseptual (di luar/dalam penjelasan lisan): Alpha Miner menghasilkan model sangat ringkas tetapi *Not Sound* dan tidak mampu memutar ulang banyak trace Sepsis (`fitness` rendah), sedangkan Inductive Miner menjamin seluruh trace log dapat diputar ulang (`fitness = 1.0`) namun mengorbankan `precision` dan `simplicity` (banyak silent transition/skip).
14. **Tunjukkan Ekspor, Dokumentasi & Repositori:**
    - Demonstrasikan ekspor (mis. SVG/PNG/CSV/JSON) atau panel `Export`, lalu tunjukkan struktur repositori GitHub, `README.md`, `requirements.txt`, dan folder `docs/`.

---

## 4. Template Deskripsi Video YouTube

```text
Judul Proyek: Process Mining Studio — PM4Py Desktop Analyzer (Proyek Tahap 2: Exercise 11.10 Sepsis Cases Event Log)

Mata Kuliah: Penambangan Data / Process Mining (Tahap 2)

Anggota Kelompok:
1. [Nama Lengkap Anggota 1] - [NIM Anggota 1]
2. [Nama Lengkap Anggota 2] - [NIM Anggota 2]
3. [Nama Lengkap Anggota 3] - [NIM Anggota 3]
4. [Nama Lengkap Anggota 4] - [NIM Anggota 4]

URL Repositori Aplikasi:
https://github.com/[username]/[nama-repositori]

Ringkasan Aplikasi:
Aplikasi desktop berbasis Python, PySide6, dan PM4Py yang merupakan pengembangan general-purpose dari Tahap 1, mendukung impor event log XES/XES.GZ, statistik overview, latihan BPIC17 (11.7, 11.15, 11.18, 11.22), Case Explorer, serta fitur Tahap 2 berupa Process Discovery (Alpha Miner default & Inductive Miner noise_threshold=0.0), visualisasi Petri net interaktif (SVG/PNG), pemeriksaan soundness (pm4py.check_soundness), evaluasi empat dimensi kualitas (fitness/log_fitness, precision, generalization, simplicity), dan ekspor hasil eksperimen.

Cara Menjalankan Aplikasi:
1. python -m venv venv
2. .\venv\Scripts\Activate.ps1  (Windows PowerShell)
3. python -m pip install -r requirements.txt
4. Pastikan Graphviz terpasang dan tersedia di PATH (dot -V)
5. python main.py
6. Pengujian otomatis: python run_tests.py
```
