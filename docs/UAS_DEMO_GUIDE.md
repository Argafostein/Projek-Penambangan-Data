# Panduan Demonstrasi Langsung UAS BPIC2012 (A.1 – C)

1. Jalankan aplikasi: `python main.py`
2. **Impor Dataset**:
   - Buka **Dataset & Status** -> klik **Pilih file .xes / .xes.gz...** -> pilih file `BPI_Challenge_2012.xes` (atau `.xes.gz`).
   - Pastikan status berubah menjadi **Valid & Aktif**, `AMOUNT_REQ` terdeteksi, dan jumlah case, event, aktivitas, serta process variant tampil.
3. **Bagian A (Event Log Filtering & Analysis)** — buka menu **BPIC2012 — UAS -> A. Event Log Filtering & Analysis**:
   - **Tab A.1**: Klik **Run Filter** -> tunjukkan jumlah case, event, aktivitas, variant, serta jawaban jumlah case `A_CANCELLED` -> klik **Save BPIC2012_A.xes** dan simpan ke `results/uas_bpic2012/BPIC2012_A.xes`.
   - **Tab A.2**: Klik **Run Filter** -> tunjukkan daftar aktivitas yang hilang setelah filter `COMPLETE`.
   - **Tab A.3**: Pastikan Min = `10000`, Max = `20000` -> klik **Run Filter** -> tunjukkan persentase `A_APPROVED` (numerator / denominator).
   - **Tab A.4**: Klik **Run Filter** -> buka tab **Analysis Evidence** -> tunjukkan jumlah & daftar case ID tanpa `O_ACCEPTED` (klik double-click untuk melihat trace lengkap di Case Explorer).
   - **Tab A.5**: Klik **Run Filter** (otomatis memakai `BPIC2012_A.xes` dari A.1) -> tunjukkan jumlah case `A_PREACCEPTED`.
   - **Tab A.6**: Klik **Run Filter** -> tunjukkan case yang mulai Nov 2011 (zona waktu asli) dan jumlah case dengan event setelah Nov 2011.
   - **Tab A.7**: Klik **Run Filter** -> tunjukkan Top 5 variant dan persentase `A_DECLINED`.
4. **Bagian B (Process Model Discovery)** — buka menu **BPIC2012 — UAS -> B. Process Model Discovery**:
   - Klik **Gunakan Hasil A.1 (BPIC2012_A.xes)** (atau **Muat File BPIC2012_A.xes...**).
   - Klik **Run All Three**.
   - Tunjukkan visualisasi Petri Net masing-masing algoritma (dengan `Tampilkan Highlight Target` aktif untuk `A_APPROVED`, `A_REGISTERED`, `A_ACTIVATED`), lalu buka tab **Perbandingan Struktur (3 Algoritma)** dan tab **Analisis Hubungan**.
5. **Bagian C (Process Model Quality Comparison)** — buka menu **BPIC2012 — UAS -> C. Process Model Quality Comparison**:
   - Klik **Evaluate All Three**.
   - Tunjukkan tabel perbandingan (`Soundness`, `Fitness`, `Precision`, `Generalization`, `Simplicity`) pada tab **Tabel Perbandingan Evaluasi**, lalu jelaskan trade-off menggunakan tab **Interpretasi Kualitas & Trade-off**.
   - Simpan bukti dengan **Export Comparison CSV** dan **Export UAS Metadata JSON**.
