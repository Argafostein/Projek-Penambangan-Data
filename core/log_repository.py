"""Manajemen Dataset & Provenance terpusat (Original Log, A-only Log, Filter Results, Discovery & Evaluation)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from core.log_loader import LogData


@dataclass
class DatasetRepository:
    """Menyimpan state provenance antara Original Log, BPIC2012_A.xes, hasil filter, dan model."""

    original_log: Optional[LogData] = None
    original_generation_id: int = 0

    a_only_log: Optional[LogData] = None
    a_only_path: Optional[str] = None
    a_only_source_fingerprint: Optional[str] = None

    filter_results: dict[str, Any] = field(default_factory=dict)
    discovery_models: dict[tuple[str, str], Any] = field(default_factory=dict)  # (algo_key, fingerprint) -> DiscoveryResult
    evaluations: dict[tuple[str, str], Any] = field(default_factory=dict)       # (algo_key, fingerprint) -> EvaluationResult

    def set_original_log(self, log: LogData, generation_id: int) -> None:
        """Tetapkan Original Log baru dan invalidasi seluruh turunan yang bergantung pada log lama."""
        self.original_log = log
        self.original_generation_id = generation_id
        self.a_only_log = None
        self.a_only_path = None
        self.a_only_source_fingerprint = None
        self.filter_results.clear()
        self.discovery_models.clear()
        self.evaluations.clear()

    def set_a_only_log(self, log: LogData, saved_path: Optional[str] = None) -> None:
        """Simpan referensi sublog A-only (BPIC2012_A.xes) yang berasal dari Original Log aktif."""
        self.a_only_log = log
        self.a_only_path = saved_path or log.path
        self.a_only_source_fingerprint = self.original_log.fingerprint if self.original_log else None

    def register_filter_result(self, filter_id: str, result: Any) -> None:
        self.filter_results[filter_id] = result

    def clear_filter_result(self, filter_id: str) -> None:
        self.filter_results.pop(filter_id, None)

    def reset_filters(self) -> None:
        self.filter_results.clear()

    def get_discovery_model(self, algorithm_key: str, log_fingerprint: str) -> Optional[Any]:
        return self.discovery_models.get((algorithm_key, log_fingerprint))

    def set_discovery_model(self, result: Any) -> None:
        key = (result.algorithm_key, result.log_fingerprint)
        self.discovery_models[key] = result
        # Hapus evaluasi lama jika model untuk (algo, fingerprint) baru saja di-run ulang
        self.evaluations.pop(key, None)

    def get_evaluation(self, algorithm_key: str, log_fingerprint: str) -> Optional[Any]:
        return self.evaluations.get((algorithm_key, log_fingerprint))

    def set_evaluation(self, result: Any) -> None:
        self.evaluations[(result.algorithm_key, result.log_fingerprint)] = result
