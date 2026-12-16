from core.model_relationship_analysis import TARGET_ACTIVITIES, analyze_target_relationships
from core.pm4py_adapter import prepare_pm4py_log
from core.process_discovery import (
    ALGORITHM_ALPHA,
    ALGORITHM_HEURISTICS,
    ALGORITHM_INDUCTIVE,
    discover_petri_net,
)
from helpers import make_log


def test_alpha_heuristics_inductive_and_relationship_analysis():
    log = make_log({
        "C1": ["A_SUBMITTED", "A_PREACCEPTED", "A_APPROVED", "A_REGISTERED", "A_ACTIVATED"],
        "C2": ["A_SUBMITTED", "A_PREACCEPTED", "A_APPROVED", "A_ACTIVATED", "A_REGISTERED"],
        "C3": ["A_SUBMITTED", "A_DECLINED"],
    })
    prep = prepare_pm4py_log(log, scope_label="BPIC2012_A.xes")

    for algo in (ALGORITHM_ALPHA, ALGORITHM_HEURISTICS, ALGORITHM_INDUCTIVE):
        res = discover_petri_net(prep, algo)
        assert res.success is True
        assert res.net is not None
        assert res.initial_marking is not None
        assert res.final_marking is not None
        assert res.summary.n_places == len(res.net.places)
        assert res.summary.n_transitions == len(res.net.transitions)
        assert res.summary.n_arcs == len(res.net.arcs)

        rel = analyze_target_relationships(
            res.net, res.initial_marking, res.final_marking, res.algorithm_name, TARGET_ACTIVITIES
        )
        assert len(rel.node_infos) == 3
        assert len(rel.pairwise_relations) == 3
