"""结果查询端点:返回 DocumentDTO(对齐 PRD §6.2)。"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import SessionLocal, get_session
from app.models import PageResult, Task, TaskStatus
from app.schemas import (
    DocumentDTO,
    DocumentMetadata,
    HeadingTOC,
    PageDTO,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["results"])


@router.get("/{task_id}/document", response_model=DocumentDTO)
async def get_document(
    task_id: str, session: SessionLocal = Depends(get_session)
) -> DocumentDTO:
    result = await session.execute(
        select(Task).options(selectinload(Task.file)).where(Task.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    # 拉取所有页结果
    pages_result = await session.execute(
        select(PageResult).where(PageResult.task_id == task_id).order_by(PageResult.page_no)
    )
    pages = list(pages_result.scalars().all())

    pages_dto: list[PageDTO] = []
    for p in pages:
        # PageResult.blocks 是 list[dict];Pydantic 会校验 Block 联合类型
        pages_dto.append(PageDTO(page_no=p.page_no, blocks=p.blocks or []))

    # 构造章节树:遍历所有 heading 块
    toc = _build_toc(pages_dto)

    # 元数据
    meta = DocumentMetadata(
        title=task.file.original_name if task.file else None,
        author=None,
        pages=task.total_pages,
        language=None,
        source=task.file.original_name if task.file else None,
    )

    return DocumentDTO(
        metadata=meta,
        toc=toc,
        pages=pages_dto,
        # M2 才会有 LLM 分析结果
    )


def _build_toc(pages: list[PageDTO]) -> list[HeadingTOC]:
    """扁平 heading 列表 → 嵌套章节树(简易栈算法)。"""
    flat: list[tuple[int, int, str]] = []   # (page_no, level, text)
    for p in pages:
        for b in p.blocks:
            # b 是 Block 联合体(已校验的 Pydantic 模型),用属性而非 dict 取值
            if getattr(b, "type", None) == "heading":
                flat.append((p.page_no, getattr(b, "level", 4), getattr(b, "text", "")))

    if not flat:
        return []

    root: list[HeadingTOC] = []
    stack: list[HeadingTOC] = []
    for page_no, level, text in flat:
        node = HeadingTOC(level=level, text=text, page_no=page_no)
        # 弹出栈顶直到栈顶 level < 当前 level
        while stack and stack[-1].level >= level:
            stack.pop()
        if stack:
            stack[-1].children.append(node)
        else:
            root.append(node)
        stack.append(node)
    return root
