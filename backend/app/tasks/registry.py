"""进程内任务注册表。

task_id -> asyncio.Task 的映射,用于:
- 暂停/继续/取消
- 服务关闭时统一清理
- 服务启动时恢复未完成任务

注意:重启后 asyncio.Task 实例丢失,但 DB 中的状态保留,
所以 resume_pending_on_startup 会把状态为 parsing/paused 的任务重新入队。
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from sqlalchemy import select, update

from app.db import SessionLocal
from app.models import Task, TaskStatus
from app.tasks.state import can_transition

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class TaskRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}
        self._resume_events: dict[str, asyncio.Event] = {}
        self._cancel_flags: dict[str, bool] = {}
        self._semaphore: asyncio.Semaphore | None = None
        self._lock = asyncio.Lock()

    def init_semaphore(self, max_concurrent: int) -> None:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max_concurrent)

    def is_cancelled(self, task_id: str) -> bool:
        return self._cancel_flags.get(task_id, False)

    def get_resume_event(self, task_id: str) -> asyncio.Event:
        if task_id not in self._resume_events:
            self._resume_events[task_id] = asyncio.Event()
            self._resume_events[task_id].set()  # 默认不暂停
        return self._resume_events[task_id]

    async def pause(self, task_id: str) -> bool:
        ev = self.get_resume_event(task_id)
        ev.clear()
        return True

    async def resume(self, task_id: str) -> bool:
        ev = self.get_resume_event(task_id)
        ev.set()
        return True

    async def register(self, task_id: str, task: asyncio.Task) -> None:
        async with self._lock:
            old = self._tasks.get(task_id)
            if old and not old.done():
                old.cancel()
            self._tasks[task_id] = task
            self._cancel_flags[task_id] = False

    async def cancel(self, task_id: str) -> bool:
        async with self._lock:
            t = self._tasks.get(task_id)
        self._cancel_flags[task_id] = True
        # 同时 resume,避免卡在 pause 等待
        await self.resume(task_id)
        if t and not t.done():
            t.cancel()
            return True
        return False

    async def cleanup(self, task_id: str) -> None:
        async with self._lock:
            self._tasks.pop(task_id, None)
            self._resume_events.pop(task_id, None)
            self._cancel_flags.pop(task_id, None)

    async def shutdown_all(self) -> None:
        async with self._lock:
            tasks = list(self._tasks.values())
        for t in tasks:
            if not t.done():
                t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        async with self._lock:
            self._tasks.clear()
            self._resume_events.clear()
            self._cancel_flags.clear()
        logger.info("所有任务已取消")

    async def resume_pending_on_startup(self) -> int:
        """服务重启后,把 parsing/paused/queued 但无活跃 asyncio.Task 的任务回队。

        created 状态的也并入,因为上传完成后立即入队。
        失败的 failed 不自动重试(用户主动触发)。
        """
        from app.tasks.runner import run_task  # 延迟导入避免循环

        resumed = 0
        async with SessionLocal() as session:
            result = await session.execute(
                select(Task).where(
                    Task.status.in_(
                        [TaskStatus.CREATED, TaskStatus.QUEUED, TaskStatus.PARSING, TaskStatus.PAUSED]
                    )
                )
            )
            pending = list(result.scalars().all())

        for task in pending:
            # 状态统一回到 QUEUED(runner 启动时会再次切到 PARSING)
            if task.status != TaskStatus.QUEUED and can_transition(task.status, TaskStatus.QUEUED):
                async with SessionLocal() as session:
                    await session.execute(
                        update(Task).where(Task.id == task.id).values(status=TaskStatus.QUEUED)
                    )
                    await session.commit()

            asyncio.create_task(run_task(task.id))
            resumed += 1

        if resumed:
            logger.info("启动时恢复了 %d 个未完成任务", resumed)
        return resumed


task_registry = TaskRegistry()
