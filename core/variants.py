"""Analisis Process Variant umum berbasis urutan lengkap aktivitas per case.

Kebijakan pengurutan trace:
    Event dalam setiap case diurutkan secara deterministik berdasarkan
    ``(timestamp, position)`` menggunakan ``mergesort`` sehingga urutan file XES
    asli terjaga apabila timestamp identik.

Kebijakan tie-breaker variant:
    Variant diurutkan berdasarkan ``case_count`` menurun (descending). Apabila
    terdapat dua atau lebih variant dengan frekuensi sama, tie-breaker deterministik
    yang digunakan adalah urutan leksikografis tuple aktivitas menaik (ascending).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from core.log_loader import LogData

VARIANT_TIE_BREAKER_POLICY = (
    "Urutan variant: frekuensi case menurun (descending), kemudian urutan "
    "leksikografis tuple aktivitas menaik (ascending) sebagai tie-breaker deterministik."
)


@dataclass(frozen=True)
class VariantRecord:
    """Satu process variant beserta daftar case anggotanya."""

    variant_id: str
    rank: int
    sequence: tuple[str, ...]
    sequence_text: str
    trace_length: int
    case_count: int
    percentage: float
    cumulative_percentage: float
    case_ids: list[str]


@dataclass(eq=False)
class VariantAnalysis:
    """Hasil analisis process variant untuk satu LogData atau DataFrame."""

    dataset_name: str
    total_cases: int
    total_events: int
    total_variants: int
    variants: list[VariantRecord]
    table: pd.DataFrame
    case_to_variant: dict[str, str]
    tie_breaker_policy: str = VARIANT_TIE_BREAKER_POLICY


def compute_variants_from_df(
    df: pd.DataFrame,
    dataset_name: str = "(memori)",
) -> VariantAnalysis:
    """Hitung seluruh process variant dari DataFrame event log standar."""
    if df is None or df.empty:
        empty_df = pd.DataFrame(
            columns=["variant_id", "sequence", "trace_length", "cases", "percentage", "cumulative_pct"]
        )
        return VariantAnalysis(
            dataset_name=dataset_name,
            total_cases=0,
            total_events=0,
            total_variants=0,
            variants=[],
            table=empty_df,
            case_to_variant={},
        )

    ordered = df.sort_values(["case_id", "timestamp", "position"], kind="mergesort")
    seq_to_cases: dict[tuple[str, ...], list[str]] = defaultdict(list)

    for cid, grp in ordered.groupby("case_id", sort=False):
        seq = tuple(str(a) for a in grp["activity"].tolist())
        seq_to_cases[seq].append(str(cid))

    # Urutkan: frekuensi descending, lalu tuple aktivitas ascending (deterministik)
    sorted_items = sorted(
        seq_to_cases.items(),
        key=lambda kv: (-len(kv[1]), kv[0]),
    )

    total_cases = sum(len(cids) for _, cids in sorted_items)
    total_events = int(len(ordered))
    variants: list[VariantRecord] = []
    case_to_variant: dict[str, str] = {}
    rows: list[dict] = []
    cum_pct = 0.0

    for rank, (seq, cids) in enumerate(sorted_items, start=1):
        vid = f"V{rank}"
        cnt = len(cids)
        pct = (cnt / total_cases * 100.0) if total_cases > 0 else 0.0
        cum_pct += pct
        seq_text = " -> ".join(seq)
        rec = VariantRecord(
            variant_id=vid,
            rank=rank,
            sequence=seq,
            sequence_text=seq_text,
            trace_length=len(seq),
            case_count=cnt,
            percentage=pct,
            cumulative_percentage=cum_pct,
            case_ids=list(cids),
        )
        variants.append(rec)
        for c in cids:
            case_to_variant[c] = vid
        rows.append(
            {
                "variant_id": vid,
                "sequence": seq_text,
                "trace_length": len(seq),
                "cases": cnt,
                "percentage": pct,
                "cumulative_pct": cum_pct,
            }
        )

    table = pd.DataFrame(rows)
    return VariantAnalysis(
        dataset_name=dataset_name,
        total_cases=total_cases,
        total_events=total_events,
        total_variants=len(variants),
        variants=variants,
        table=table,
        case_to_variant=case_to_variant,
    )


def compute_variants(log: Optional[LogData]) -> VariantAnalysis:
    """Hitung process variant untuk ``LogData`` aktif."""
    if log is None:
        return compute_variants_from_df(pd.DataFrame(), dataset_name="(tidak ada)")
    return compute_variants_from_df(log.df, dataset_name=log.file_name)
