"""Utilitas ekspor khusus eksperimen UAS BPIC2012 ke results/uas_bpic2012/."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from core.event_log_filtering import FilterResult
from core.model_comparison import (
    build_evaluation_comparison_table,
    build_evaluation_raw_records,
    build_structure_comparison_table,
)
from core.model_evaluation import EvaluationResult
from core.process_discovery import DiscoveryResult
from core.variants import VARIANT_TIE_BREAKER_POLICY
from utils.versions import get_versions

ENCODING = "utf-8-sig"
DEFAULT_UAS_DIR = Path("results") / "uas_bpic2012"


def export_uas_filter_summary_csv(results: dict[str, FilterResult], path: str) -> int:
    """Simpan ringkasan seluruh hasil filter A.1–A.7 ke CSV."""
    rows: list[dict[str, Any]] = []
    for fid in sorted(results):
        r = results[fid]
        rows.append(
            {
                "filter_id": r.filter_id,
                "filter_name": r.filter_name,
                "source_label": r.source_label,
                "source_fingerprint": r.source_fingerprint,
                "scope_type": r.scope_type,
                "parameters": json.dumps(r.parameters, ensure_ascii=False),
                "before_cases": r.before_stats["cases"],
                "before_events": r.before_stats["events"],
                "before_activities": r.before_stats["activities"],
                "before_variants": r.before_stats["variants"],
                "after_cases": r.after_stats["cases"],
                "after_events": r.after_stats["events"],
                "after_activities": r.after_stats["activities"],
                "after_variants": r.after_stats["variants"],
                "numerator": r.numerator if r.numerator is not None else "",
                "denominator": r.denominator if r.denominator is not None else "",
                "percentage": r.percentage if r.percentage is not None else "",
                "analysis_question": r.analysis_question,
                "analysis_answer": r.analysis_answer,
            }
        )
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False, encoding=ENCODING)
    return len(rows)


def export_model_comparison_csv(
    evaluations: dict[str, EvaluationResult],
    path: str,
) -> int:
    """Simpan tabel perbandingan evaluasi (format PDF + nilai presisi penuh) ke CSV."""
    records = build_evaluation_raw_records(evaluations)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if records:
        pd.DataFrame(records).to_csv(out, index=False, encoding=ENCODING)
    else:
        build_evaluation_comparison_table(evaluations).to_csv(out, index=False, encoding=ENCODING)
    return len(records)


def export_uas_experiment_json(
    original_name: str,
    original_fingerprint: str,
    a_only_name: str,
    a_only_fingerprint: str,
    filter_results: dict[str, FilterResult],
    models: dict[str, DiscoveryResult],
    evaluations: dict[str, EvaluationResult],
    path: str,
) -> str:
    """Simpan metadata lengkap eksperimen UAS BPIC2012 ke JSON."""
    payload = {
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "versions": get_versions(),
        "policies": {
            "trace_ordering": "(case_id, timestamp UTC, position asli XES) menggunakan stable mergesort",
            "timezone": "Timestamp lokal asli dipertahankan dari XML XES untuk A.6; timestamp UTC untuk durasi",
            "variant_tie_breaker": VARIANT_TIE_BREAKER_POLICY,
        },
        "original_dataset": {"name": original_name, "fingerprint": original_fingerprint},
        "a_only_dataset": {"name": a_only_name, "fingerprint": a_only_fingerprint},
        "filtering_summary": {
            fid: {
                "filter_name": r.filter_name,
                "source_label": r.source_label,
                "parameters": r.parameters,
                "before_stats": r.before_stats,
                "after_stats": r.after_stats,
                "numerator": r.numerator,
                "denominator": r.denominator,
                "percentage": r.percentage,
                "analysis_answer": r.analysis_answer,
            }
            for fid, r in sorted(filter_results.items())
        },
        "structure_comparison": build_structure_comparison_table(models).to_dict(orient="records"),
        "evaluation_comparison": build_evaluation_raw_records(evaluations),
    }
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(out)
