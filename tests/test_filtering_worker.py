from functools import partial

from gui.panel_filtering import _filter_task


def test_filter_task_can_be_submitted_to_run_task_without_keyword_arguments():
    marker = object()
    generation_id = 17

    task = partial(
        _filter_task,
        lambda value: value,
        marker,
        generation_id=generation_id,
    )

    assert task() == (generation_id, marker)
