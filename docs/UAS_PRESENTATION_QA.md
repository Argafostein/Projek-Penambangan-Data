# Panduan Tanya-Jawab Presentasi UAS BPIC2012

1. **Event-level vs Case-level Filtering**:
   - *Event-level* (A.1, A.2) menyaring baris event individual sehingga panjang trace dapat berkurang (trace kosong dibuang).
   - *Case-level* (A.3, A.4, A.5, A.6, A.7) memilih case yang memenuhi syarat lalu mempertahankan **seluruh event** asli pada case tersebut.
2. **Process Variant**:
   - Urutan lengkap nama aktivitas dalam satu trace (termasuk pengulangan, mis. `[A, B, B, C]` != `[A, B, C]`). Diurutkan berdasarkan frekuensi case menurun dengan tie-breaker leksikografis deterministik.
3. **AMOUNT_REQ**:
   - Atribut level case (`case:AMOUNT_REQ` / `AMOUNT_REQ`). Aplikasi memvalidasi nilai numerik tanpa mengisi default buatan untuk missing/invalid value.
4. **Zona Waktu Asli vs UTC**:
   - PM4Py menormalisasi `time:timestamp` ke UTC saat `read_xes`. Untuk A.6, aplikasi mengekstrak string timestamp asli dari XML XES agar batas November 2011 dievaluasi pada zona waktu lokal asli (mis. `2011-11-01T00:30+01:00` tetap November 2011, bukan 31 Oktober UTC).
5. **Independensi Filter**:
   - Original Log bersifat immutable; A.1–A.4, A.6, A.7 selalu membaca Original Log, sedangkan A.5, Bagian B, dan Bagian C membaca `BPIC2012_A.xes`.
6. **Algoritma Discovery**:
   - *Alpha Miner*: berbasis relasi ordering langsung; cepat tetapi sensitif noise dan tidak menjamin soundness pada proses kompleks/loop pendek.
   - *Heuristics Miner*: berbasis frekuensi & dependency threshold; lebih tahan noise, namun dapat menghasilkan model tidak sound.
   - *Inductive Miner*: berbasis process tree divide-and-conquer; menjamin Petri Net yang **Sound** (dengan `noise_threshold=0.0` cenderung menghasilkan model dengan fitness tinggi namun bisa kurang presisi jika banyak variasi).
7. **Lima Dimensi Evaluasi**:
   - *Soundness*: kebenaran formal Workflow Net (bebas deadlock/livelock/dead task).
   - *Fitness* (`log_fitness` TBR): kemampuan model memutar ulang perilaku log.
   - *Precision*: pembatasan perilaku tambahan yang tidak ada di log.
   - *Generalization*: estimasi kemampuan menghadapi perilaku baru yang valid.
   - *Simplicity*: kesederhanaan struktur model.
8. **Hubungan `A_APPROVED`, `A_REGISTERED`, `A_ACTIVATED`**:
   - Dianalisis langsung dari struktur Petri Net (arc, place, silent transition `tau`) dan eksplorasi reachability marking terbatas pada masing-masing model (sekuensial, paralel/konkuren, choice, atau loop).
