from core.model_comparison import (
    build_evaluation_comparison_table,
    build_quality_interpretation,
    build_structure_comparison_table,
)
from core.model_evaluation import evaluate_model
from core.pm4py_adapter import prepare_pm4py_log
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_HEURISTICS,
    ALGORITHM_INDUCTIVE,
    discover_petri_net,
)
from helpers import make_log


def test_structure_and_evaluation_comparison_tables():
    log = make_log({
        "C1": ["A_SUBMITTED", "A_APPROVED", "A_REGISTERED", "A_ACTIVATED"],
        "C2": ["A_SUBMITTED", "A_APPROVED", "A_REGISTERED", "A_ACTIVATED"],
        "C3": ["A_SUBMITTED", "A_DECLINED"],
    })
    prep = prepare_pm4py_log(log, scope_label="BPIC2012_A.xes")

    models = {}
    evals = {}
    for algo in (ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE):
        d = discover_petri_net(prep, algo)
        models[algo] = d
        evals[algo] = evaluate_model(d)

    struct_df = build_structure_comparison_table(models)
    assert list(struct_df.columns) == ["Parameter", "Alpha Miner", "Heuristics Miner", "Inductive Miner"]
    assert "Place" in struct_df["Parameter"].tolist()

    eval_df = build_evaluation_comparison_table(evals)
    assert list(eval_df.columns) == ["Parameter", "Alpha Miner", "Heuristics Miner", "Inductive Miner"]
    assert list(eval_df["Parameter"]) == ["Soundness", "Fitness", "Precision", "Generalization", "Simplicity"]

    interp = build_quality_interpretation(evals)
    assert "Soundness" in interp
    assert "Inductive Miner" in interp
