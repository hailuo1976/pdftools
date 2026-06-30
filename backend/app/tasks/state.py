"""任务状态机(对齐 PRD §5.2)。

合法转换:
    created → queued → parsing ⇄ paused → completed
                    ↘              ↘
                     failed ←──────┘

任何状态都可以 → failed(created 之外都可以)。
"""

from __future__ import annotations

from app.models import TaskStage, TaskStatus


_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.CREATED: {TaskStatus.QUEUED, TaskStatus.FAILED},
    TaskStatus.QUEUED: {TaskStatus.PARSING, TaskStatus.FAILED, TaskStatus.PAUSED},
    TaskStatus.PARSING: {
        TaskStatus.PAUSED,
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.QUEUED,  # worker 重启后从 parsing 回到 queued
    },
    TaskStatus.PAUSED: {TaskStatus.QUEUED, TaskStatus.PARSING, TaskStatus.FAILED},
    TaskStatus.COMPLETED: set(),  # 终态
    TaskStatus.FAILED: {TaskStatus.QUEUED},  # 仅通过显式重试离开
}


def can_transition(from_: TaskStatus, to: TaskStatus) -> bool:
    return to in _TRANSITIONS.get(from_, set())


def transition(from_: TaskStatus, to: TaskStatus) -> TaskStatus:
    if not can_transition(from_, to):
        raise ValueError(f"非法状态转换: {from_.value} → {to.value}")
    return to


def stage_for_status(status: TaskStatus) -> TaskStage:
    """根据任务状态推断前端展示的阶段标签。"""
    return {
        TaskStatus.CREATED: TaskStage.UPLOAD,
        TaskStatus.QUEUED: TaskStage.UPLOAD,
        TaskStatus.PARSING: TaskStage.PARSE,
        TaskStatus.PAUSED: TaskStage.PARSE,
        TaskStatus.COMPLETED: TaskStage.DONE,
        TaskStatus.FAILED: TaskStage.PARSE,
    }[status]
