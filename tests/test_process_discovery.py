from pathlib import Path

import pm4py

from core.log_loader import load_log
from core.pm4py_adapter import prepare_pm4py_log
from core.process_discovery import ALGORITHM_ALPHA, ALGORITHM_INDUCTIVE, discover_petri_net

SAMPLE_XES = Path(__file__).resolve().parent.parent / "sample_data" / "sample_log.xes"
GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"


def test_alpha_and_inductive_on_sample_and_general_logs():
    for path in (SAMPLE_XES, GENERAL_LOG):
        log = load_log(str(path))
        prep = prepare_pm4py_log(log)

        res_alpha = discover_petri_net(prep, ALGORITHM_ALPHA, log_generation_id=1)
        res_ind = discover_petri_net(prep, ALGORITHM_INDUCTIVE, log_generation_id=1)

        for res in (res_alpha, res_ind):
            assert res.success is True
            assert res.net is not None
            assert res.initial_marking is not None
            assert res.final_marking is not None
            assert res.summary.n_places >= 1
            assert res.summary.n_transitions >= 1
            assert res.summary.n_arcs >= 1
            assert res.discovery_time_s >= 0.0
            assert res.n_cases == log.n_cases
            assert res.n_events == log.n_events
            assert res.n_activities == log.n_activities

        assert res_alpha.parameters == {"preset": "default"}
        assert res_ind.parameters == {"noise_threshold": 0.0}
        assert res_alpha.log_fingerprint == res_ind.log_fingerprint
        assert res_alpha.run_id != res_ind.run_id


def test_discovery_matches_direct_pm4py_calls():
    log = load_log(str(GENERAL_LOG))
    prep = prepare_pm4py_log(log)

    res_alpha = discover_petri_net(prep, ALGORITHM_ALPHA)
    direct_net, direct_im, direct_fm = pm4py.discover_petri_net_alpha(prep.df)
    assert len(res_alpha.net.places) == len(direct_net.places)
    assert len(res_alpha.net.transitions) == len(direct_net.transitions)
    assert len(res_alpha.net.arcs) == len(direct_net.arcs)
    assert len(res_alpha.initial_marking) == len(direct_im)
    assert len(res_alpha.final_marking) == len(direct_fm)

    res_ind = discover_petri_net(prep, ALGORITHM_INDUCTIVE)
    ind_net, ind_im, ind_fm = pm4py.discover_petri_net_inductive(prep.df, noise_threshold=0.0)
    assert len(res_ind.net.places) == len(ind_net.places)
    assert len(res_ind.net.transitions) == len(ind_net.transitions)
    assert len(res_ind.net.arcs) == len(ind_net.arcs)
    assert len(res_ind.initial_marking) == len(ind_im)
    assert len(res_ind.final_marking) == len(ind_fm)
