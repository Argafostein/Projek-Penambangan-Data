import json
from pathlib import Path

import pandas as pd
import pm4py

from core.log_loader import load_log
from core.model_evaluation import evaluate_model
from core.process_discovery import ALGORITHM_ALPHA, discover_petri_net
from utils.experiment_export import (
    export_evaluation_csv,
    export_experiment_json,
    export_model_png,
    export_model_pnml,
    export_model_svg,
)

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"


def test_export_experiment_files_and_na_handling(tmp_path, monkeypatch):
    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_ALPHA, log_generation_id=7)
    monkeypatch.setattr(
        pm4py,
        "precision_token_based_replay",
        lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("Precision failed")),
    )
    ev = evaluate_model(disc)

    csv_path = tmp_path / "eval.csv"
    json_path = tmp_path / "exp.json"
    png_path = tmp_path / "net.png"
    svg_path = tmp_path / "net.svg"
    pnml_path = tmp_path / "net.pnml"

    n_rows = export_evaluation_csv(disc, ev, str(csv_path))
    assert n_rows == 5
    df = pd.read_csv(csv_path, encoding="utf-8-sig", keep_default_na=False)
    assert set(df["dimension"]) == {"Soundness", "Fitness", "Precision", "Generalization", "Simplicity"}
    prec_row = df[df["dimension"] == "Precision"].iloc[0]
    assert prec_row["value"] == "N/A"
    assert "Precision failed" in str(prec_row["na_reason"])

    export_experiment_json(disc, ev, str(json_path))
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["dataset_name"] == "general_hospital_log.xes"
    assert payload["algorithm_name"] == "Alpha Miner"
    assert payload["log_fingerprint"] == disc.log_fingerprint
    assert payload["evaluation"]["metrics"]["precision"]["status"] == "N/A"

    export_model_png(disc, str(png_path))
    export_model_svg(disc, str(svg_path))
    export_model_pnml(disc, str(pnml_path))
    assert png_path.stat().st_size > 0
    assert svg_path.stat().st_size > 0
    assert pnml_path.stat().st_size > 0
