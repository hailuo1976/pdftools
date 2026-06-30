"""WebSocket 端点:推送任务进度事件。"""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Task
from app.tasks.events import progress_bus

logger = logging.getLogger(__name__)

router = APIRouter(tags=["ws"])


@router.websocket("/ws/tasks/{task_id}")
async def task_progress_ws(websocket: WebSocket, task_id: str) -> None:
    """订阅 task_id 的进度事件。

    连接建立后:
    1) 校验任务存在
    2) 立即推送当前快照(done_pages/total_pages/status)
    3) 循环从订阅队列读取事件并推送
    """
    await websocket.accept()

    # 校验任务存在
    async with SessionLocal() as session:
        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if not task:
            await websocket.send_json({"type": "error", "message": "任务不存在"})
            await websocket.close()
            return
        # 推送初始快照
        await websocket.send_json({
            "type": "snapshot",
            "task_id": task_id,
            "status": task.status.value,
            "stage": task.current_stage.value,
            "done_pages": task.done_pages,
            "total_pages": task.total_pages,
            "error": task.error,
        })

    # 订阅事件总线
    queue = await progress_bus.subscribe(task_id)
    try:
        while True:
            event = await asyncio.wait_for(queue.get(), timeout=30.0)
            await websocket.send_json(event)
    except asyncio.TimeoutError:
        # 心跳:防止代理切断空闲连接
        await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WS 推送异常 task=%s", task_id)
    finally:
        await progress_bus.unsubscribe(task_id, queue)
        try:
            await websocket.close()
        except Exception:
            pass
