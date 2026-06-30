"""进度事件总线。

runner 把进度事件 publish 到这里,WS handler 订阅对应 task_id 的队列。
进程内单例,服务重启后订阅者会丢失(MVP 可接受)。
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from app.schemas import ProgressEvent

logger = logging.getLogger(__name__)


class ProgressBus:
    def __init__(self) -> None:
        # task_id -> set[asyncio.Queue]
        self._subs: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, task_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._subs[task_id].add(q)
        return q

    async def unsubscribe(self, task_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        async with self._lock:
            self._subs.get(task_id, set()).discard(q)

    async def publish(self, task_id: str, event: ProgressEvent | dict[str, Any]) -> None:
        if isinstance(event, ProgressEvent):
            data = event.model_dump()
        else:
            data = event
        async with self._lock:
            subs = list(self._subs.get(task_id, set()))
        for q in subs:
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                # 慢消费者:丢弃旧事件,保留最新
                logger.warning("WS 订阅者队列已满,task_id=%s", task_id)


# 全局单例
progress_bus = ProgressBus()
