"""任务执行器:状态机驱动的解析循环。

核心职责:
1. 加载 Task 与 UploadFile
2. 校验文件 → 更新 total_pages
3. 取已完成页号集合(断点续传核心)
4. 按页循环:暂停检查 → 解析 → 落库 → 上报进度
5. 完成或失败时更新状态

PyMuPDF 是同步库,所有 page 调用通过 run_in_executor 在默认线程池中执行,
避免阻塞 asyncio 事件循环。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionLocal
from app.errors import ErrorType, FileLevelError, PageLevelError, classify_unknown
from app.models import PageResult, Task, TaskStage, TaskStatus
from app.pipeline.parser import PdfParser, open_pdf
from app.pipeline import extract_blocks, sort_reading_order, ocr_recognize
from app.pipeline.structure import has_text_layer
from app.schemas import ProgressEvent
from app.tasks.events import progress_bus
from app.tasks.registry import task_registry
from app.tasks.state import can_transition

logger = logging.getLogger(__name__)


# ----------------------- 工具函数 -----------------------

async def _set_task_state(task_id: str, status: TaskStatus | None = None,
                          stage: TaskStage | None = None,
                          error: dict | None = None,
                          increments: dict[str, int] | None = None) -> None:
    values: dict[str, Any] = {}
    if status is not None:
        values["status"] = status
    if stage is not None:
        values["current_stage"] = stage
    if error is not None:
        values["error"] = error
    if increments:
        for k, v in increments.items():
            col = Task.__table__.c[k]
            values[k] = col + v
    if not values:
        return
    async with SessionLocal() as session:
        await session.execute(update(Task).where(Task.id == task_id).values(**values))
        await session.commit()


async def _load_task(task_id: str) -> tuple[Task, str] | None:
    """加载任务与文件路径。"""
    from sqlalchemy.orm import selectinload

    async with SessionLocal() as session:
        result = await session.execute(
            select(Task).options(selectinload(Task.file)).where(Task.id == task_id)
        )
        task = result.scalar_one_or_none()
        if not task:
            return None
        return task, task.file.stored_path


async def _get_completed_pages(task_id: str) -> set[int]:
    """查已完成页号集合(断点续传:已存在则跳过)。"""
    async with SessionLocal() as session:
        result = await session.execute(
            select(PageResult.page_no).where(PageResult.task_id == task_id)
        )
        return {row[0] for row in result.all()}


def _parse_page_sync(path: str, page_no: int) -> list[dict[str, Any]]:
    """同步:打开 PDF → 解析单页 → 返回 blocks。

    注意每页都重新 open 是低效的;实际实现按"一批页"打开一次。
    这里保留接口供 runner 编排,见 _parse_batch_sync。
    """
    with open_pdf(path) as doc:
        page = doc.load_page(page_no)
        if not has_text_layer(page):
            # 异步上下文里调用同步 OCR:这里直接抛 PageLevelError,
            # runner 会捕获并记录(OCR 是 M2)。
            raise PageLevelError(
                ErrorType.OCR_FAILED,
                f"页面无文本层,需 OCR(M2 范围)。page_no={page_no}",
                page_no=page_no,
                stage="ocr",
                recoverable=False,
            )
        blocks = extract_blocks(page, page_no)
        return sort_reading_order(blocks)


# ----------------------- 主流程 -----------------------

async def run_task(task_id: str) -> None:
    """执行整个任务。设计为可被 asyncio.create_task 调度。"""
    from app.config import settings

    task_registry.init_semaphore(settings.max_concurrent_tasks)

    loaded = await _load_task(task_id)
    if loaded is None:
        logger.error("任务不存在: %s", task_id)
        return
    task, file_path = loaded

    # 进入并发闸
    assert task_registry._semaphore is not None
    async with task_registry._semaphore:
        try:
            await _run_task_inner(task_id, file_path, task.total_pages, task.done_pages)
        except asyncio.CancelledError:
            logger.warning("任务被取消: %s", task_id)
            await _set_task_state(task_id, status=TaskStatus.PAUSED)
            raise
        except Exception as exc:
            logger.exception("任务异常: %s", task_id)
            err = classify_unknown(exc, stage="parse").to_dict(include_stack=True)
            await _set_task_state(task_id, status=TaskStatus.FAILED, error=err)
            await progress_bus.publish(
                task_id,
                ProgressEvent(type="failed", task_id=task_id, status="failed", message=err["message"]),
            )
        finally:
            await task_registry.cleanup(task_id)


async def _run_task_inner(task_id: str, file_path: str,
                           total_pages_known: int, done_pages_known: int) -> None:
    # 状态:QUEUED → PARSING
    await _set_task_state(task_id, status=TaskStatus.PARSING, stage=TaskStage.PARSE)
    await progress_bus.publish(
        task_id,
        ProgressEvent(type="status", task_id=task_id, status="parsing", stage="parse"),
    )

    # 1) 探测文件信息
    parser = PdfParser(file_path)
    loop = asyncio.get_running_loop()
    info = await loop.run_in_executor(None, parser.probe)
    total_pages = info.page_count
    # 直接覆写 total_pages
    async with SessionLocal() as session:
        await session.execute(
            update(Task).where(Task.id == task_id).values(total_pages=total_pages)
        )
        await session.commit()

    # 2) 断点续传:取已完成页号
    completed = await _get_completed_pages(task_id)
    done_pages = len(completed)
    if done_pages:
        logger.info("任务 %s 从第 %d 页继续(共 %d 页)", task_id, done_pages, total_pages)

    # 3) 按页循环
    for page_no in range(total_pages):
        # 取消
        if task_registry.is_cancelled(task_id):
            await _set_task_state(task_id, status=TaskStatus.PAUSED)
            return

        # 暂停
        resume_ev = task_registry.get_resume_event(task_id)
        await resume_ev.wait()
        if task_registry.is_cancelled(task_id):
            await _set_task_state(task_id, status=TaskStatus.PAUSED)
            return

        if page_no in completed:
            continue

        # 解析单页(线程池)
        try:
            blocks = await loop.run_in_executor(None, _parse_page_sync, file_path, page_no)
            page_error = None
        except PageLevelError as e:
            blocks = []
            page_error = e.to_dict()
            logger.warning("页 %d 失败: %s", page_no, e.message)
            await progress_bus.publish(
                task_id,
                ProgressEvent(
                    type="page_error",
                    task_id=task_id,
                    page_no=page_no,
                    message=e.message,
                ),
            )
        except Exception as e:
            blocks = []
            err = classify_unknown(e, stage="parse")
            page_error = err.to_dict()
            logger.exception("页 %d 解析异常", page_no)

        # 持久化 PageResult
        try:
            async with SessionLocal() as session:
                pr = PageResult(
                    task_id=task_id,
                    page_no=page_no,
                    blocks=blocks,
                    page_error=page_error,
                )
                session.add(pr)
                await session.commit()
        except SQLAlchemyError:
            logger.exception("PageResult 落库失败 task=%s page=%d", task_id, page_no)
            # 落库失败视为页失败,继续下一页
            continue

        done_pages += 1
        await _set_task_state(task_id, increments={"done_pages": 1})
        await progress_bus.publish(
            task_id,
            ProgressEvent(
                type="page_done",
                task_id=task_id,
                page_no=page_no,
                done_pages=done_pages,
                total_pages=total_pages,
            ),
        )

    # 4) 完成
    await _set_task_state(
        task_id, status=TaskStatus.COMPLETED, stage=TaskStage.DONE, error=None
    )
    await progress_bus.publish(
        task_id,
        ProgressEvent(
            type="completed",
            task_id=task_id,
            status="completed",
            done_pages=done_pages,
            total_pages=total_pages,
        ),
    )
