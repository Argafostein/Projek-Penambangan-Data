from pathlib import Path

from core.log_loader import load_log
from core.petri_visualizer import (
    detect_graphviz_status,
    render_petri_net,
    save_petri_net_image,
    save_petri_net_pnml,
)
from core.process_discovery import ALGORITHM_INDUCTIVE, discover_petri_net

GENERAL_LOG = Path(__file__).resolve().parent.parent / "sample_data" / "general_hospital_log.xes"


def test_render_petri_net_svg_and_png_and_export(tmp_path):
    gv = detect_graphviz_status()
    assert gv.python_package_available is True
    assert gv.dot_available is True

    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_INDUCTIVE)

    rendered = render_petri_net(disc.net, disc.initial_marking, disc.final_marking)
    assert rendered.success is True
    assert b"<svg" in rendered.svg_bytes
    assert rendered.png_bytes.startswith(b"\x89PNG")

    png_file = tmp_path / "model.png"
    svg_file = tmp_path / "model.svg"
    pnml_file = tmp_path / "model.pnml"
    save_petri_net_image(disc.net, disc.initial_marking, disc.final_marking, str(png_file))
    save_petri_net_image(disc.net, disc.initial_marking, disc.final_marking, str(svg_file))
    save_petri_net_pnml(disc.net, disc.initial_marking, disc.final_marking, str(pnml_file))

    assert png_file.is_file() and png_file.stat().st_size > 0
    assert svg_file.is_file() and svg_file.stat().st_size > 0
    assert pnml_file.is_file() and pnml_file.stat().st_size > 0


def test_missing_graphviz_returns_graceful_error(monkeypatch):
    log = load_log(str(GENERAL_LOG))
    disc = discover_petri_net(log, ALGORITHM_INDUCTIVE)

    monkeypatch.setattr("core.petri_visualizer.find_dot_executable", lambda: None)
    rendered = render_petri_net(disc.net, disc.initial_marking, disc.final_marking)
    assert rendered.success is False
    assert "Graphviz" in rendered.error_message
