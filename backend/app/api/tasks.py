"""任务相关 REST 端点。

- POST   /api/tasks           上传文件 + 创建任务 + 入队
- GET    /api/tasks           任务列表(支持 status 过滤)
- GET    /api/tasks/{id}      任务详情
- POST   /api/tasks/{id}/pause
- POST   /api/tasks/{id}/resume
- POST   /api/tasks/{id}/retry
- DELETE /api/tasks/{id}      取消 + 删除
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db import SessionLocal, get_session
from app.models import Task, TaskStage, TaskStatus, UploadFile as UploadFileModel
from app.schemas import TaskDTO, TaskListDTO
from app.tasks.registry import task_registry
from app.tasks.runner import run_task
from app.tasks.state import can_transition

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

# 允许的扩展名
_ALLOWED_EXT = {".pdf"}


@router.post("", response_model=TaskDTO, status_code=status.HTTP_201_CREATED)
async def create_task(file: UploadFile = File(...)) -> TaskDTO:
    """上传 PDF + 创建任务 + 入队。"""
    # 校验扩展名
    filename = file.filename or "upload.pdf"
    ext = Path(filename).suffix.lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的格式: {ext},仅支持 PDF",
        )

    # 读入内存(MVP 简化:限制 256MB);大文件场景应改为分片写盘
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"文件过大,上限 {settings.max_upload_mb}MB",
        )

    # 落盘
    file_id = uuid.uuid4().hex
    stored_path = settings.upload_path / f"{file_id}{ext}"
    try:
        with open(stored_path, "wb") as f:
            f.write(data)
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"保存文件失败: {e}") from e

    # 创建 UploadFile + Task
    async with SessionLocal() as session:
        upload = UploadFileModel(
            id=file_id,
            original_name=filename,
            stored_path=str(stored_path),
            size=len(data),
            total_pages=None,  # runner 探测后回填
        )
        task = Task(
            file_id=file_id,
            status=TaskStatus.QUEUED,
            current_stage=TaskStage.UPLOAD,
        )
        session.add_all([upload, task])
        await session.commit()
        await session.refresh(task)
        await session.refresh(upload)
        dto = TaskDTO.from_model(task, file=upload)

    # 异步入队
    asyncio.create_task(run_task(task.id))
    return dto


@router.get("", response_model=TaskListDTO)
async def list_tasks(
    status_filter: TaskStatus | None = Query(None, alias="status"),
    session: SessionLocal = Depends(get_session),
) -> TaskListDTO:
    query = select(Task).options(selectinload(Task.file))
    if status_filter:
        query = query.where(Task.status == status_filter)
    query = query.order_by(Task.created_at.desc())
    result = await session.execute(query)
    tasks = list(result.scalars().all())
    return TaskListDTO(items=[TaskDTO.from_model(t) for t in tasks], total=len(tasks))


@router.get("/{task_id}", response_model=TaskDTO)
async def get_task(task_id: str, session: SessionLocal = Depends(get_session)) -> TaskDTO:
    result = await session.execute(
        select(Task).options(selectinload(Task.file)).where(Task.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return TaskDTO.from_model(task)


@router.post("/{task_id}/pause", response_model=TaskDTO)
async def pause_task(task_id: str, session: SessionLocal = Depends(get_session)) -> TaskDTO:
    task = await _get_task_or_404(session, task_id)
    if not can_transition(task.status, TaskStatus.PAUSED):
        raise HTTPException(
            status_code=409,
            detail=f"当前状态 {task.status.value} 无法暂停",
        )
    await task_registry.pause(task_id)
    task.status = TaskStatus.PAUSED
    await session.commit()
    await session.refresh(task)
    return TaskDTO.from_model(task)


@router.post("/{task_id}/resume", response_model=TaskDTO)
async def resume_task(task_id: str, session: SessionLocal = Depends(get_session)) -> TaskDTO:
    task = await _get_task_or_404(session, task_id)
    if not can_transition(task.status, TaskStatus.QUEUED):
        raise HTTPException(
            status_code=409,
            detail=f"当前状态 {task.status.value} 无法继续",
        )
    task.status = TaskStatus.QUEUED
    await session.commit()
    await session.refresh(task)
    await task_registry.resume(task_id)
    # 重新调度
    asyncio.create_task(run_task(task_id))
    return TaskDTO.from_model(task)


@router.post("/{task_id}/retry", response_model=TaskDTO)
async def retry_task(task_id: str, session: SessionLocal = Depends(get_session)) -> TaskDTO:
    task = await _get_task_or_404(session, task_id)
    if task.status != TaskStatus.FAILED:
        raise HTTPException(
            status_code=409,
            detail=f"仅失败任务可重试,当前: {task.status.value}",
        )
    if task.retry_count >= task.max_retries:
        raise HTTPException(
            status_code=409,
            detail=f"已达重试上限 {task.max_retries}",
        )
    task.status = TaskStatus.QUEUED
    task.retry_count += 1
    task.error = None
    await session.commit()
    await session.refresh(task)
    asyncio.create_task(run_task(task_id))
    return TaskDTO.from_model(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: str, session: SessionLocal = Depends(get_session)) -> None:
    task = await _get_task_or_404(session, task_id)
    upload = task.file
    # 取消运行中的 asyncio.Task
    await task_registry.cancel(task_id)
    # 删除数据库记录(cascade 会清理 PageResult)
    await session.delete(task)
    await session.delete(upload)
    await session.commit()
    # 清理磁盘文件
    try:
        Path(upload.stored_path).unlink(missing_ok=True)
    except OSError as e:
        logger.warning("删除磁盘文件失败: %s", e)


async def _get_task_or_404(session, task_id: str) -> Task:
    result = await session.execute(
        select(Task).options(selectinload(Task.file)).where(Task.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task
