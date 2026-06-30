"""pipeline + 状态机单测。"""

from __future__ import annotations

import pytest

from app.tasks.state import TaskStatus, can_transition, transition


def test_state_machine_legal_transitions():
    assert can_transition(TaskStatus.CREATED, TaskStatus.QUEUED)
    assert can_transition(TaskStatus.QUEUED, TaskStatus.PARSING)
    assert can_transition(TaskStatus.PARSING, TaskStatus.PAUSED)
    assert can_transition(TaskStatus.PAUSED, TaskStatus.PARSING)
    assert can_transition(TaskStatus.PARSING, TaskStatus.COMPLETED)
    assert can_transition(TaskStatus.FAILED, TaskStatus.QUEUED)


def test_state_machine_illegal_transitions():
    assert not can_transition(TaskStatus.CREATED, TaskStatus.COMPLETED)
    assert not can_transition(TaskStatus.COMPLETED, TaskStatus.PARSING)
    assert not can_transition(TaskStatus.CREATED, TaskStatus.PARSING)


def test_transition_raises_on_illegal():
    with pytest.raises(ValueError):
        transition(TaskStatus.COMPLETED, TaskStatus.PARSING)


@pytest.mark.asyncio
async def test_progress_bus_pubsub():
    from app.tasks.events import progress_bus

    task_id = "test-task"
    q = await progress_bus.subscribe(task_id)
    await progress_bus.publish(
        task_id,
        {"type": "page_done", "task_id": task_id, "done_pages": 1, "total_pages": 10},
    )
    event = await q.get()
    assert event["type"] == "page_done"
    assert event["done_pages"] == 1
    await progress_bus.unsubscribe(task_id, q)


def test_reading_order_sort_by_y():
    from app.pipeline.reading_order import sort_reading_order

    blocks = [
        {"type": "paragraph", "bbox": {"x0": 0, "y0": 100, "x1": 10, "y1": 110}, "text": "b"},
        {"type": "paragraph", "bbox": {"x0": 0, "y0": 50, "x1": 10, "y1": 60}, "text": "a"},
    ]
    out = sort_reading_order(blocks)
    assert out[0]["text"] == "a"
    assert out[1]["text"] == "b"
