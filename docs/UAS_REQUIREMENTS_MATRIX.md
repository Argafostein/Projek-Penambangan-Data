# UAS BPIC2012 Requirements Traceability Matrix

Dokumen acuan: `Soal UAS Penambangan Data 2026-2027 - online.pdf` (CPMK12-2).

| No | Persyaratan Soal UAS | Implementasi Core | Menu / Panel GUI | Pengujian | Status |
|---|---|---|---|---|---|
| 1 | Impor dataset BPI Challenge 2012 (.xes / .xes.gz) dengan preservasi `AMOUNT_REQ` & zona waktu asli | `core/log_loader.py` (`extract_original_xes_timestamps`, `extract_case_amount_req`) | `General Analysis -> Dataset & Status` | `test_log_loader.py`, `test_original_timezone.py` | Tested |
| 2 | Manajemen provenance Original Log vs `BPIC2012_A.xes` vs hasil filter independen | `core/log_repository.py` (`DatasetRepository`) | Seluruh panel UAS | `test_bpic2012_uas.py`, `test_gui_uas.py` | Tested |
| 3 | Fitur umum Process Variant (urutan aktivitas lengkap, frekuensi desc, tie-breaker leksikografis) | `core/variants.py` (`compute_variants`) | `General Analysis -> Process Variants`, `Dataset`, `Overview`, `Panel A` | `test_variants.py`, `test_gui_uas.py` | Tested |
| 4 | A.1 Activity filtering (`A_` prefix), simpan `BPIC2012_A.xes`, jumlah case `A_CANCELLED` | `core/uas_bpic2012.py` (`run_a1_activity_filter`), `core/xes_export.py` | `BPIC2012 — UAS -> A -> A.1` | `test_bpic2012_uas.py`, `test_xes_roundtrip.py` | Tested |
| 5 | A.2 Lifecycle filtering (`COMPLETE`), daftar aktivitas yang hilang | `core/uas_bpic2012.py` (`run_a2_lifecycle_filter`) | `BPIC2012 — UAS -> A -> A.2` | `test_bpic2012_uas.py` | Tested |
| 6 | A.3 Case attribute filtering (`10000 <= AMOUNT_REQ <= 20000`), persentase `A_APPROVED` | `core/uas_bpic2012.py` (`run_a3_amount_req_filter`) | `BPIC2012 — UAS -> A -> A.3` | `test_bpic2012_uas.py` | Tested |
| 7 | A.4 Case activity filtering (`A_APPROVED` full trace), daftar case tanpa `O_ACCEPTED` | `core/uas_bpic2012.py` (`run_a4_approved_without_o_accepted`) | `BPIC2012 — UAS -> A -> A.4` | `test_bpic2012_uas.py` | Tested |
| 8 | A.5 Start & End filtering pada `BPIC2012_A.xes` (`A_SUBMITTED` & `A_DECLINED`), hitung `A_PREACCEPTED` | `core/uas_bpic2012.py` (`run_a5_start_end_filter`) | `BPIC2012 — UAS -> A -> A.5` | `test_bpic2012_uas.py` | Tested |
| 9 | A.6 Time filtering (mulai Nov 2011 zona waktu asli), case dengan event setelah Nov 2011 | `core/uas_bpic2012.py` (`run_a6_time_filter_november_2011`) | `BPIC2012 — UAS -> A -> A.6` | `test_original_timezone.py`, `test_bpic2012_uas.py` | Tested |
| 10 | A.7 Variant filtering (Top 5 process variant), persentase `A_DECLINED` | `core/uas_bpic2012.py` (`run_a7_top_variants_filter`) | `BPIC2012 — UAS -> A -> A.7` | `test_bpic2012_uas.py` | Tested |
| 11 | B. Discovery Alpha, Heuristics, Inductive Miner pada `BPIC2012_A.xes` + visualisasi marking + tabel struktur | `core/process_discovery.py`, `core/model_comparison.py` | `BPIC2012 — UAS -> B. Process Model Discovery` | `test_heuristics_discovery.py`, `test_gui_uas.py` | Tested |
| 12 | B. Analisis hubungan `A_APPROVED`, `A_REGISTERED`, `A_ACTIVATED` pada setiap Petri Net | `core/model_relationship_analysis.py` | `BPIC2012 — UAS -> B -> Tab Analisis Hubungan` | `test_heuristics_discovery.py` | Tested |
| 13 | C. Evaluasi Soundness & 4 metrik (Fitness, Precision, Generalization, Simplicity) + tabel perbandingan PDF + interpretasi | `core/model_evaluation.py`, `core/model_comparison.py` | `BPIC2012 — UAS -> C. Process Model Quality Comparison` | `test_model_comparison.py`, `test_gui_uas.py` | Tested |
| 14 | Case Explorer & Export hasil (XES, CSV, JSON, PNG, SVG, PNML) | `gui/case_explorer.py`, `utils/uas_export.py` | `Utilities -> Case Explorer`, tombol Export di setiap panel | `test_gui_uas.py`, `test_xes_roundtrip.py` | Tested |
| 15 | Eksperimen pada dataset asli `BPI_Challenge_2012.xes(.gz)` | Menunggu file dataset asli di mesin pengguna | — | — | Blocked (file `BPI_Challenge_2012.xes/.xes.gz` belum tersedia di workspace/Downloads) |
