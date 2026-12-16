# UAS BPIC2012 Test Report

## Environment
- OS: Windows
- Python: `3.11.9`
- PM4Py: `2.7.23.15`
- PySide6: `6.12.0`
- Pandas: `3.0.6`
- NumPy: `2.4.6`

## Baseline Test
- Command: `python -m pytest -q`
- Result: **57 passed, 0 failed, 0 skipped** (86.79s)

## Post-Implementation Verification
1. Syntax & Bytecode Check:
   - Command: `python -m compileall -q core gui utils main.py`
   - Result: **Exit code 0 (PASS)**
2. Full Automated Test Suite (Baseline + UAS BPIC2012):
   - Command: `$env:QT_QPA_PLATFORM="offscreen"; python -m pytest -q`
   - Result: **64 passed, 0 failed, 0 skipped** (20.60s)
   - Cakupan test baru:
     - `tests/test_original_timezone.py` (preservasi zona waktu asli XES/XES.GZ & boundary Nov/Des A.6)
     - `tests/test_xes_roundtrip.py` (ekspor `BPIC2012_A.xes` + validasi round-trip)
     - `tests/test_variants.py` (urutan sequence, pengulangan, tie-breaker deterministik)
     - `tests/test_bpic2012_uas.py` (seluruh A.1–A.7 & independensi urutan eksekusi)
     - `tests/test_heuristics_discovery.py` (Alpha, Heuristics, Inductive + analisis hubungan `A_APPROVED`, `A_REGISTERED`, `A_ACTIVATED`)
     - `tests/test_model_comparison.py` (tabel struktur & evaluasi 5 dimensi + interpretasi)
     - `tests/test_gui_uas.py` (end-to-end `MainWindow`, navigasi UAS, Case Explorer, reset tanpa hapus original log)

## Blocker Eksperimen Dataset Asli
- File `BPI_Challenge_2012.xes` / `BPI_Challenge_2012.xes.gz` belum tersedia secara lokal di workspace maupun folder `Downloads`/`Desktop`. Pengujian pada dataset asli BPIC2012 menunggu file tersebut diimpor melalui GUI (`Dataset & Status -> Pilih file .xes / .xes.gz...`).
