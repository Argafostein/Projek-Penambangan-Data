"""Analisis hubungan aktivitas target (A_APPROVED, A_REGISTERED, A_ACTIVATED) pada Petri Net."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

import pm4py

from core.petri_visualizer import RenderedPetriNet, render_petri_net

TARGET_ACTIVITIES = ("A_APPROVED", "A_REGISTERED", "A_ACTIVATED")


@dataclass
class TransitionNodeInfo:
    """Informasi struktural satu transition target pada Petri Net."""

    activity: str
    found_count: int
    connected: bool
    input_places: list[str] = field(default_factory=list)
    output_places: list[str] = field(default_factory=list)
    predecessors: list[str] = field(default_factory=list)
    successors: list[str] = field(default_factory=list)
    via_silent_predecessors: list[str] = field(default_factory=list)
    via_silent_successors: list[str] = field(default_factory=list)


@dataclass
class PairwiseRelation:
    """Hubungan perilaku & struktural antara dua aktivitas target."""

    activity_a: str
    activity_b: str
    relation: str  # "Sekuensial (A -> B)", "Sekuensial (B -> A)", "Paralel / Konkuren", "Choice (Eksklusif)", "Loop", "Tidak Terhubung / Tidak Ditemukan", "Perlu Interpretasi Manual"
    evidence: str


@dataclass
class RelationshipReport:
    """Laporan lengkap analisis hubungan tiga aktivitas target pada satu model Petri Net."""

    algorithm_name: str
    target_activities: tuple[str, ...]
    node_infos: list[TransitionNodeInfo]
    pairwise_relations: list[PairwiseRelation]
    reachability_explored_states: int
    reachability_truncated: bool
    summary_text: str


def _visible_neighbors_upstream(start_place: Any) -> tuple[list[str], list[str]]:
    """Telusuri transition visible di hulu suatu place (langsung & melalui silent transition)."""
    direct: set[str] = set()
    via_tau: set[str] = set()
    visited_places: set[Any] = {start_place}
    queue: deque[tuple[Any, bool]] = deque([(start_place, False)])

    while queue:
        place, passed_tau = queue.popleft()
        for arc in getattr(place, "in_arcs", set()):
            trans = arc.source
            lbl = getattr(trans, "label", None)
            if lbl is not None:
                if passed_tau:
                    via_tau.add(str(lbl))
                else:
                    direct.add(str(lbl))
            else:
                for t_in in getattr(trans, "in_arcs", set()):
                    prev_p = t_in.source
                    if prev_p not in visited_places:
                        visited_places.add(prev_p)
                        queue.append((prev_p, True))
    return sorted(direct), sorted(via_tau)


def _visible_neighbors_downstream(start_place: Any) -> tuple[list[str], list[str]]:
    """Telusuri transition visible di hilir suatu place (langsung & melalui silent transition)."""
    direct: set[str] = set()
    via_tau: set[str] = set()
    visited_places: set[Any] = {start_place}
    queue: deque[tuple[Any, bool]] = deque([(start_place, False)])

    while queue:
        place, passed_tau = queue.popleft()
        for arc in getattr(place, "out_arcs", set()):
            trans = arc.target
            lbl = getattr(trans, "label", None)
            if lbl is not None:
                if passed_tau:
                    via_tau.add(str(lbl))
                else:
                    direct.add(str(lbl))
            else:
                for t_out in getattr(trans, "out_arcs", set()):
                    next_p = t_out.target
                    if next_p not in visited_places:
                        visited_places.add(next_p)
                        queue.append((next_p, True))
    return sorted(direct), sorted(via_tau)


def _enabled_transitions(net: Any, marking: dict[Any, int]) -> list[Any]:
    enabled = []
    for t in getattr(net, "transitions", set()):
        in_arcs = getattr(t, "in_arcs", set())
        if all(marking.get(arc.source, 0) >= getattr(arc, "weight", 1) for arc in in_arcs):
            enabled.append(t)
    return enabled


def _fire_transition(marking: dict[Any, int], trans: Any) -> dict[Any, int]:
    new_m = dict(marking)
    for arc in getattr(trans, "in_arcs", set()):
        w = getattr(arc, "weight", 1)
        new_val = new_m.get(arc.source, 0) - w
        if new_val <= 0:
            new_m.pop(arc.source, None)
        else:
            new_m[arc.source] = new_val
    for arc in getattr(trans, "out_arcs", set()):
        w = getattr(arc, "weight", 1)
        new_m[arc.target] = new_m.get(arc.target, 0) + w
    return new_m


def _marking_key(marking: dict[Any, int]) -> tuple[tuple[str, int], ...]:
    return tuple(sorted((str(getattr(p, "name", p)), int(cnt)) for p, cnt in marking.items() if cnt > 0))


def _bounded_reachability(
    net: Any,
    initial_marking: Any,
    targets: tuple[str, ...],
    max_states: int = 350,
    max_depth: int = 24,
) -> tuple[dict[str, set[str]], set[tuple[str, str]], set[str], int, bool]:
    """Eksplorasi reachability marking terbatas untuk bukti firing order antar aktivitas target."""
    target_set = set(targets)
    co_concurrent: set[tuple[str, str]] = set()
    # Catat urutan firing antar target yang teramati pada jalur dari initial_marking
    observed_orders: set[tuple[str, str]] = set()  # (a, b) artinya a pernah ter-fire sebelum b
    repeatable_targets: set[str] = set()

    if not initial_marking:
        return {}, co_concurrent, repeatable_targets, 0, False

    init_dict = {p: int(c) for p, c in initial_marking.items() if int(c) > 0}
    init_key = _marking_key(init_dict)
    visited: set[tuple[tuple[str, int], ...]] = {init_key}
    # State queue: (marking_dict, depth, fired_targets_tuple)
    queue: deque[tuple[dict[Any, int], int, tuple[str, ...]]] = deque([(init_dict, 0, ())])
    truncated = False

    while queue:
        m, depth, history = queue.popleft()
        enabled = _enabled_transitions(net, m)

        # Cek apakah dua target berbeda sama-sama enabled di marking ini (kandidat paralel/choice)
        enabled_targets = sorted({str(t.label) for t in enabled if getattr(t, "label", None) in target_set})
        for i in range(len(enabled_targets)):
            for j in range(i + 1, len(enabled_targets)):
                co_concurrent.add((enabled_targets[i], enabled_targets[j]))

        if depth >= max_depth:
            truncated = True
            continue

        for t in enabled:
            lbl = getattr(t, "label", None)
            next_history = history
            if lbl in target_set:
                lbl_s = str(lbl)
                if lbl_s in history:
                    repeatable_targets.add(lbl_s)
                for prev in history:
                    if prev != lbl_s:
                        observed_orders.add((prev, lbl_s))
                next_history = history + (lbl_s,)

            next_m = _fire_transition(m, t)
            nk = _marking_key(next_m)
            if nk not in visited:
                if len(visited) >= max_states:
                    truncated = True
                    continue
                visited.add(nk)
                queue.append((next_m, depth + 1, next_history))
            elif next_history != history:
                # Kembali ke marking yang sudah dikunjungi setelah menembakkan target -> potensi loop
                for prev in next_history:
                    if next_history.count(prev) > 1:
                        repeatable_targets.add(prev)

    pair_orders: dict[str, set[str]] = {}
    for a, b in observed_orders:
        pair_orders.setdefault(a, set()).add(b)
    return pair_orders, co_concurrent, repeatable_targets, len(visited), truncated


def analyze_target_relationships(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    algorithm_name: str,
    targets: tuple[str, ...] = TARGET_ACTIVITIES,
) -> RelationshipReport:
    """Analisis struktural & reachability terbatas untuk A_APPROVED, A_REGISTERED, A_ACTIVATED."""
    transitions = list(getattr(net, "transitions", set()))
    node_infos: list[TransitionNodeInfo] = []

    for act in targets:
        matched = [t for t in transitions if getattr(t, "label", None) == act]
        if not matched:
            node_infos.append(TransitionNodeInfo(activity=act, found_count=0, connected=False))
            continue

        in_places: set[str] = set()
        out_places: set[str] = set()
        preds: set[str] = set()
        succs: set[str] = set()
        tau_preds: set[str] = set()
        tau_succs: set[str] = set()

        for t in matched:
            for arc in getattr(t, "in_arcs", set()):
                p = arc.source
                in_places.add(str(getattr(p, "name", p)))
                d_p, t_p = _visible_neighbors_upstream(p)
                preds.update(d_p)
                tau_preds.update(t_p)
            for arc in getattr(t, "out_arcs", set()):
                p = arc.target
                out_places.add(str(getattr(p, "name", p)))
                d_s, t_s = _visible_neighbors_downstream(p)
                succs.update(d_s)
                tau_succs.update(t_s)

        connected = bool(in_places or out_places)
        node_infos.append(
            TransitionNodeInfo(
                activity=act,
                found_count=len(matched),
                connected=connected,
                input_places=sorted(in_places),
                output_places=sorted(out_places),
                predecessors=sorted(preds),
                successors=sorted(succs),
                via_silent_predecessors=sorted(tau_preds),
                via_silent_successors=sorted(tau_succs),
            )
        )

    pair_orders, co_concurrent, repeatable, n_states, truncated = _bounded_reachability(
        net, initial_marking, targets
    )

    info_by_act = {ni.activity: ni for ni in node_infos}
    pairwise: list[PairwiseRelation] = []
    for i in range(len(targets)):
        for j in range(i + 1, len(targets)):
            a, b = targets[i], targets[j]
            na, nb = info_by_act[a], info_by_act[b]
            if na.found_count == 0 or nb.found_count == 0:
                pairwise.append(
                    PairwiseRelation(
                        a,
                        b,
                        "Tidak Ditemukan",
                        f"Transition tidak lengkap di model ({a}: {na.found_count}, {b}: {nb.found_count}).",
                    )
                )
                continue
            if not na.connected or not nb.connected:
                pairwise.append(
                    PairwiseRelation(
                        a,
                        b,
                        "Tidak Terhubung",
                        f"Salah satu transition tidak memiliki arc input/output yang terhubung.",
                    )
                )
                continue

            a_before_b = b in pair_orders.get(a, set())
            b_before_a = a in pair_orders.get(b, set())
            concurrent_pair = (min(a, b), max(a, b)) in co_concurrent
            shared_in = set(na.input_places) & set(nb.input_places)

            if a_before_b and not b_before_a:
                rel = f"Sekuensial ({a} -> {b})"
                ev = f"Pada reachability terbatas ({n_states} marking), {a} selalu ter-fire sebelum {b}."
            elif b_before_a and not a_before_b:
                rel = f"Sekuensial ({b} -> {a})"
                ev = f"Pada reachability terbatas ({n_states} marking), {b} selalu ter-fire sebelum {a}."
            elif a_before_b and b_before_a:
                if a in repeatable or b in repeatable:
                    rel = "Loop / Urutan Bolak-balik"
                    ev = f"Keduanya dapat ter-fire dalam kedua urutan dan salah satu berulang dalam loop."
                elif concurrent_pair and not shared_in:
                    rel = "Paralel / Konkuren"
                    ev = f"Keduanya dapat aktif bersamaan (place input terpisah) dan ter-fire dalam kedua urutan."
                else:
                    rel = "Perlu Interpretasi Manual (Kedua Urutan Teramati)"
                    ev = f"Kedua urutan firing teramati ({n_states} marking); periksa struktur place & tau pada visualisasi."
            else:
                if shared_in:
                    rel = "Choice (Eksklusif)"
                    ev = f"Berbagi input place {sorted(shared_in)} dan tidak pernah ter-fire bersama pada jalur yang dieksplorasi."
                elif truncated:
                    rel = "Perlu Interpretasi Manual (Reachability Terbatas)"
                    ev = f"Batas eksplorasi ({n_states} marking) tercapai sebelum keduanya teramati dalam satu jalur."
                else:
                    rel = "Choice / Tidak Teramati Bersama"
                    ev = f"Tidak ada jalur firing yang mengaktifkan keduanya bersamaan dalam {n_states} marking."

            pairwise.append(PairwiseRelation(a, b, rel, ev))

    summary_lines = [
        f"Model: {algorithm_name} | Eksplorasi reachability: {n_states} marking"
        + (" (terbatas/truncated)" if truncated else " (selesai)")
    ]
    for ni in node_infos:
        if ni.found_count == 0:
            summary_lines.append(f"- {ni.activity}: TIDAK DITEMUKAN pada Petri Net.")
        else:
            dup_note = f" (muncul {ni.found_count}x)" if ni.found_count > 1 else ""
            summary_lines.append(
                f"- {ni.activity}{dup_note}: in={ni.input_places}, out={ni.output_places}, "
                f"pred={ni.predecessors}, succ={ni.successors}"
                + (f", via_tau_pred={ni.via_silent_predecessors}" if ni.via_silent_predecessors else "")
                + (f", via_tau_succ={ni.via_silent_successors}" if ni.via_silent_successors else "")
            )
    for pr in pairwise:
        summary_lines.append(f"- Hubungan {pr.activity_a} & {pr.activity_b}: {pr.relation} ({pr.evidence})")

    return RelationshipReport(
        algorithm_name=algorithm_name,
        target_activities=targets,
        node_infos=node_infos,
        pairwise_relations=pairwise,
        reachability_explored_states=n_states,
        reachability_truncated=truncated,
        summary_text="\n".join(summary_lines),
    )


def render_highlighted_petri_net(
    net: Any,
    initial_marking: Any,
    final_marking: Any,
    targets: tuple[str, ...] = TARGET_ACTIVITIES,
) -> RenderedPetriNet:
    """Render Petri Net dengan highlight warna pada transition target, place tetangga, dan arc terkait."""
    target_set = set(targets)
    decorations: dict[Any, dict[str, str]] = {}

    for t in getattr(net, "transitions", set()):
        if getattr(t, "label", None) in target_set:
            decorations[t] = {"color": "#FDE047", "label": str(t.label)}
            for arc in getattr(t, "in_arcs", set()):
                decorations[arc] = {"color": "#DC2626", "penwidth": "2.4"}
                decorations[arc.source] = {"color": "#FCA5A5"}
            for arc in getattr(t, "out_arcs", set()):
                decorations[arc] = {"color": "#2563EB", "penwidth": "2.4"}
                decorations[arc.target] = {"color": "#93C5FD"}

    try:
        from pm4py.visualization.petri_net import visualizer as pn_vis
        from core.petri_visualizer import detect_graphviz_status, _svg_bytes_to_png_bytes

        gv_status = detect_graphviz_status()
        if not gv_status.dot_available:
            return render_petri_net(net, initial_marking, final_marking, include_png=False)

        gviz = pn_vis.apply(
            net,
            initial_marking,
            final_marking,
            decorations=decorations,
            parameters={"format": "svg"},
        )
        svg_bytes = gviz.pipe(format="svg")
        return RenderedPetriNet(
            success=bool(svg_bytes),
            svg_bytes=svg_bytes,
            png_bytes=b"",
            graphviz_status=gv_status,
        )
    except Exception:
        return render_petri_net(net, initial_marking, final_marking, include_png=False)
