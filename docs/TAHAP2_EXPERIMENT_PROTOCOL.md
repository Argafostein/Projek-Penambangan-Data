# Protokol Eksperimen Sepsis — Exercise 11.10 (`TAHAP2_EXPERIMENT_PROTOCOL.md`)

**Studi Kasus:** Exercise 11.10 (*Fundamentals of Business Process Management*, Dumas dkk.)  
**Dataset Resmi:** *Sepsis Cases — Event Log*, 4TU.ResearchData (`doi:10.4121/uuid:915d2bfb-7e84-49ad-a286-dc35f063a460`)  
**Sumber Unduhan Resmi:**
- URL 4TU.ResearchData: `https://data.4tu.nl/articles/dataset/Sepsis_Cases_-_Event_Log/12707639`
- URL file resmi `.xes.gz`: `https://data.4tu.nl/file/33632f3c-5c48-40cf-8d8f-2db57f5a6ce7/643dccf2-985a-459e-835c-a82bce1c0339`
- Tautan pendek instruksi: `http://tinyurl.com/SepsisLog`
- Lokasi file di repositori: `sample_data/Sepsis Cases - Event Log.xes.gz`

---

## 1. Lingkungan & Versi Dependency Eksperimen

| Komponen | Versi Aktual |
|---|---|
| **OS** | Windows (win32) |
| **Python** | 3.11.9 |
| **PM4Py** | 2.7.23.15 |
| **PySide6** | 6.12.0 |
| **pandas** | 3.0.6 |
| **numpy** | 2.4.6 |
| **graphviz (Python)** | 0.21 |
| **Graphviz (`dot`)** | `dot - graphviz version 13.1.0 (20250701.0955)` |
| **pytest** | 9.2.0 |

---

## 2. Kebijakan Preprocessing & Kesamaan Input

Kedua algoritma (**Alpha Miner** dan **Inductive Miner**) wajib mengevaluasi **input yang sama persis**:
1. **Impor Resmi:** `core/log_loader.py::load_log()` memanggil `pm4py.read_xes("sample_data/Sepsis Cases - Event Log.xes.gz")`.
2. **Pemetaan Atribut:**
   - `case:concept:name` -> `case_id` (Case ID, wajib, tidak boleh kosong/whitespace)
   - `concept:name` -> `activity` (Activity, wajib, tidak boleh kosong/whitespace)
   - `time:timestamp` -> `timestamp` (Timestamp UTC, wajib)
   - `lifecycle:transition` -> `lifecycle` (opsional; terdeteksi pada Sepsis)
   - `org:resource` -> `resource` (opsional; tidak tersedia pada Sepsis karena Sepsis memakai `org:group`, dan tidak menghalangi discovery)
3. **Cakupan Data:** **Full Sepsis Log** (`1.050` unique cases, `15.214` events, `16` unique activities). Tidak ada sampling, tidak ada pemotongan trace, tidak ada filtering lifecycle, dan tidak ada penghapusan aktivitas langka secara tersembunyi.
4. **Adapter Deterministik (`core/pm4py_adapter.py::prepare_pm4py_log`):**
   - Mengurutkan salinan DataFrame berdasarkan `["case_id", "timestamp", "position"]` dengan `kind="mergesort"` sehingga urutan kemunculan event asli pada XES (`position`) tetap terjaga ketika timestamp identik.
   - Memformat dengan `pm4py.format_dataframe(raw_pm4py_df, case_id="case:concept:name", activity_key="concept:name", timestamp_key="time:timestamp")`.
   - Menghitung **SHA-256 Log Fingerprint** deterministik (`compute_pm4py_df_fingerprint`) atas seluruh triple `(case:concept:name, concept:name, time:timestamp)` untuk memverifikasi kesamaan input antar-eksperimen.

---

## 3. Parameter Algoritma & Fungsi Evaluasi PM4Py

### Discovery (`core/process_discovery.py`)
- **Alpha Miner:** `pm4py.discover_petri_net_alpha(prepared.df)` dengan pengaturan **default**.
- **Inductive Miner:** `pm4py.discover_petri_net_inductive(prepared.df, noise_threshold=0.0)` dengan baseline **`noise_threshold = 0.0`**.
- **Pengukuran Waktu Discovery:** Diukur menggunakan `time.perf_counter()` **secara ketat** hanya membungkus pemanggilan fungsi discovery PM4Py (tidak mencakup impor file, preprocessing, rendering Graphviz, evaluasi kualitas, maupun ekspor).

### Correctness & Kualitas Model (`core/model_evaluation.py`)
Seluruh evaluasi dijalankan secara independen dengan parameter **default** PM4Py:
1. **Soundness:** `pm4py.check_soundness(net, im, fm)` (menangani return tuple `(bool, diagnostics)` tanpa `bool(tuple)`, dengan batas waktu 25 detik pada subprocess terisolasi untuk mencegah hang tak terbatas akibat ledakan ruang keadaan pada graf ketercapaian Petri net besar).
2. **Fitness:** `pm4py.fitness_token_based_replay(log_df, net, im, fm)["log_fitness"]` (nilai utama wajib `log_fitness`, bukan `average_trace_fitness` atau `perc_fit_traces`).
3. **Precision:** `pm4py.precision_token_based_replay(log_df, net, im, fm)`.
4. **Generalization:** `pm4py.generalization_tbr(log_df, net, im, fm)`.
5. **Simplicity:** `pm4py.simplicity_petri_net(net, im, fm)`.

---

## 4. Reproduksibilitas Eksperimen

Eksperimen dapat direproduksi melalui GUI (`python main.py`) maupun skrip runner GUI offscreen terotomasi:
```powershell
python tools/run_sepsis_experiment.py
```
Seluruh keluaran aktual disimpan ke folder `results/` (SVG, PNG, PNML, CSV evaluasi, dan JSON konfigurasi/hasil).
