"""导出端点:txt / markdown / json。"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.results import get_document
from app.db import SessionLocal, get_session
from app.models import Task
from app.schemas import DocumentDTO

from app.exporters import export_document, ExportFormat

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["exports"])


@router.get("/{task_id}/export")
async def export_task(
    task_id: str,
    format: ExportFormat = Query(..., description="导出格式: txt | markdown | json"),
    session: SessionLocal = Depends(get_session),
) -> StreamingResponse:
    """导出任务结果。

    所有格式都以 UTF-8 流式返回,Content-Disposition 触发浏览器下载。
    """
    document = await get_document(task_id, session)  # type: ignore[arg-type]

    suffix = {"txt": ".txt", "markdown": ".md", "json": ".json"}[format]
    base_name = (document.metadata.source or f"task-{task_id}").rsplit(".", 1)[0]
    filename = f"{base_name}{suffix}"

    content = export_document(document, format)

    return StreamingResponse(
        iter([content]),
        media_type=_media_type(format),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _media_type(fmt: ExportFormat) -> str:
    return {
        "txt": "text/plain; charset=utf-8",
        "markdown": "text/markdown; charset=utf-8",
        "json": "application/json; charset=utf-8",
    }[fmt]
