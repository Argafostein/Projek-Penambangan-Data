from core.variants import compute_variants
from helpers import make_log


def test_variants_sequence_repeat_and_deterministic_tie_breaker():
    log = make_log({
        "C1": ["A", "B", "C"],
        "C2": ["A", "C", "B"],       # urutan berbeda
        "C3": ["A", "B", "B", "C"],  # pengulangan berbeda
        "C4": ["A", "C", "B"],       # freq 2 -> V1
        "C5": ["A", "B", "C"],       # freq 2 -> tie-breaker leksikografis: ("A","B","C") < ("A","C","B")
    })
    va = compute_variants(log)
    assert va.total_cases == 5
    assert va.total_variants == 3

    assert va.variants[0].sequence == ("A", "B", "C")
    assert va.variants[0].case_count == 2
    assert va.variants[1].sequence == ("A", "C", "B")
    assert va.variants[1].case_count == 2
    assert va.variants[2].sequence == ("A", "B", "B", "C")
    assert va.variants[2].case_count == 1
    assert abs(va.variants[-1].cumulative_percentage - 100.0) < 1e-9
