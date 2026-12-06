# Hasil Eksperimen Aktual Sepsis — Exercise 11.10 (`TAHAP2_EXPERIMENT_RESULTS.md`)

**Dataset Resmi:** `sample_data/Sepsis Cases - Event Log.xes.gz` (*Sepsis Cases — Event Log*, 4TU.ResearchData, `doi:10.4121/uuid:915d2bfb-7e84-49ad-a286-dc35f063a460`)  
**Cakupan Log:** **Full Log** — **1.050 unique cases**, **15.214 events**, **16 unique activities** (`has_lifecycle=True`, `has_resource=False`)  
**Log Fingerprint (SHA-256 PM4Py Adapter):** `3e645af14a28c61b7defc1e463fac1b17faeffbb1977ef0dcf66af94c8a2625a` *(identik pada kedua eksperimen)*  
**Versi PM4Py:** `2.7.23.15` (Python `3.11.9`, PySide6 `6.12.0`)  
**Sumber Artefak Ekspor:** `results/sepsis_alpha_experiment.json`, `results/sepsis_alpha_evaluation.csv`, `results/sepsis_inductive_experiment.json`, `results/sepsis_inductive_evaluation.csv`, serta file `.svg`, `.png`, dan `.pnml` di folder `results/`.

---

## 1. Ringkasan Hasil Kedua Algoritma (Full Sepsis Log)

| Dimensi / Metrik | Alpha Miner (`default`) | Inductive Miner (`noise_threshold=0.0`) |
|---|---|---|
| **Run ID** | `run-a1e7d0d615` | `run-1f91a68cd8` |
| **Input Cases / Events / Activities** | 1.050 / 15.214 / 16 | 1.050 / 15.214 / 16 |
| **Discovery Time (`time.perf_counter`)** | **0.154290 s** | **1.177580 s** |
| **Places / Transitions (Visible / Silent) / Arcs** | 6 / 16 (16 / 0) / 34 | 39 / 50 (16 / 34) / 116 |
| **Initial Marking** | `{start: 1}` | `{source: 1}` |
| **Final Marking** | `{end: 1}` | `{sink: 1}` |
| **Soundness (`pm4py.check_soundness`)** | **Not Sound** (`0.006 s`) | **N/A** (Timeout 25 s pada Woflan) |
| **Fitness (`log_fitness`)** | **0.265890** (`0.26588961197193384`) | **1.000000** (`1.0`) |
| **Precision (`precision_token_based_replay`)** | **0.442642** (`0.4426422388436003`) | **0.257621** (`0.25762075419340746`) |
| **Generalization (`generalization_tbr`)** | **0.913179** (`0.9131789227698267`) | **0.902453** (`0.9024534736155712`) |
| **Simplicity (`simplicity_petri_net`)** | **0.478261** (`0.4782608695652174`) | **0.622378** (`0.6223776223776223`) |

---

## 2. Detail Hasil & Diagnostik Alpha Miner

- **Konfigurasi:** `pm4py.discover_petri_net_alpha(prepared.df)` dengan pengaturan default PM4Py.
- **Correctness (Soundness):**
  - **Status:** `Not Sound` (`is_sound = False`, return type asli `tuple`).
  - **Diagnostik Woflan:** `["Input is ok.", "Petri Net is a not a worflow net."]`.
  - **Interpretasi:** Alpha Miner gagal menangani kompleksitas log Sepsis yang memiliki banyak loop, skip aktivitas opsional, dan panjang trace bervariasi sehingga menghasilkan struktur yang tidak memenuhi sifat Workflow Net yang terhubung penuh.
- **Empat Dimensi Kualitas:**
  - **Fitness (`0.2659`):** Rendah; diagnostik TBR mencatat `perc_fit_traces = 0.0%` dan `average_trace_fitness = 0.2940`. Sebagian besar trace Sepsis tidak dapat diputar ulang secara sempurna karena banyak relasi ketergantungan tidak tertangkap atau terblokir oleh place yang kaku.
  - **Precision (`0.4426`):** Lebih tinggi dibanding Inductive Miner, karena model Alpha Miner membatasi jumlah jalur paralel bebas meskipun tidak mampu memutar ulang seluruh perilaku log.
  - **Generalization (`0.9132`):** Tinggi karena setiap transisi dan place yang sedikit jumlahnya sering dilalui oleh 1.050 case.
  - **Simplicity (`0.4783`):** Berdasarkan metode `arc_degree` bawaan PM4Py (`simplicity_petri_net`), meskipun hanya memiliki 6 place dan 16 transisi, rata-rata derajat koneksi (`34` arc pada `22` node) membuat rasio arc-degree-nya bernilai `0.4783`.

---

## 3. Detail Hasil & Diagnostik Inductive Miner

- **Konfigurasi:** `pm4py.discover_petri_net_inductive(prepared.df, noise_threshold=0.0)`.
- **Correctness (Soundness):**
  - **Status:** `N/A` (status evaluasi keseluruhan: `Partial Failure`, namun keempat metrik kualitas tetap berhasil dihitung secara independen).
  - **Alasan N/A:** `TimeoutError: pm4py.check_soundness (Woflan) melebihi batas waktu 25 detik (kemungkinan ledakan ruang keadaan pada graf ketercapaian Petri net berparalelisme tinggi).`
  - **Penjelasan Transparan:** Model Inductive Miner pada log Sepsis memiliki `39` place, `50` transition (`34` di antaranya adalah *silent transition* $\tau$), dan `116` arc dengan banyak blok paralel/opsional/loop bersarang. Meskipun secara teoretis Process Tree hasil Inductive Miner *sound by construction*, verifikasi graf ketercapaian eksplisit di Woflan mengalami *state-space explosion*. Aplikasi secara jujur menampilkan `N/A` beserta penyebabnya tanpa mengganti status menjadi `Sound` atau `0`.
- **Empat Dimensi Kualitas:**
  - **Fitness (`1.0000`):** Sempurna (`log_fitness = 1.0`, `perc_fit_traces = 100.0%`). Pada `noise_threshold = 0.0`, Inductive Miner menjamin seluruh 1.050 trace dalam Sepsis Log dapat diputar ulang tanpa penalti token hilang/tersisa.
  - **Precision (`0.2576`):** Rendah; karena banyak aktivitas opsional dan paralel dimodelkan menggunakan *silent skip transitions* ($\tau$) serta loop, model mengizinkan banyak kombinasi urutan aktivitas yang tidak pernah terjadi di event log (*underfitting*).
  - **Generalization (`0.9025`):** Tinggi, menunjukkan elemen-elemen model cukup sering terpakai sepanjang 1.050 case.
  - **Simplicity (`0.6224`):** Lebih tinggi daripada Alpha Miner menurut metrik `arc_degree` bawaan PM4Py karena meskipun node-nya lebih banyak (`89` node total), setiap node rata-rata memiliki derajat arc lebih rendah (`116` arc total) dibanding model Alpha Miner yang padat terhubung (`34` arc pada `22` node).

---

## 4. Analisis Trade-off Antarmodel (Di Luar Aplikasi)

1. **Fitness vs. Precision:**
   - **Inductive Miner (`noise_threshold=0.0`)** memaksimalkan *fitness* (`1.0000`) dengan mengorbankan *precision* (`0.2576`) karena menghasilkan model sangat permisif (*flower-like* pada beberapa sub-proses).
   - **Alpha Miner (`default`)** memperoleh *precision* lebih tinggi (`0.4426`), tetapi *fitness* anjlok (`0.2659`) dengan `0%` *fitting traces* dan berstatus `Not Sound`.
2. **Kesimpulan Metodologis:** Tidak ada skor gabungan berbobot tunggal. Pemilihan model bergantung pada tujuan analisis: untuk kepatuhan *replay* penuh pada proses klinis Sepsis yang sangat bervariasi, Inductive Miner jauh lebih unggul pada *fitness* (`1.0000` vs `0.2659`), sedangkan peningkatan *precision* pada Inductive Miner biasanya memerlukan penyesuaian `noise_threshold > 0.0` (di luar baseline wajib `0.0`).
