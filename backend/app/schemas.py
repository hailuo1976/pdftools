"""Pydantic DTO,严格对齐 PRD §6.2 的 Document 结构。

这些类型同时是 API 响应、前端 TypeScript 类型、导出 JSON 的契约。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models import TaskStage, TaskStatus


# ---- Block 类型(对齐 PRD §6.2) ----

BlockType = Literal["heading", "paragraph", "list", "table", "image"]


class BBox(BaseModel):
    """坐标元数据(PDF 点坐标,origin top-left)。"""

    x0: float
    y0: float
    x1: float
    y1: float


class BlockBase(BaseModel):
    type: BlockType
    page_no: int
    bbox: BBox | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class HeadingBlock(BlockBase):
    type: Literal["heading"] = "heading"
    level: int = Field(ge=1, le=6)   # H1-H6
    text: str


class ParagraphBlock(BlockBase):
    type: Literal["paragraph"] = "paragraph"
    text: str


class ListBlock(BlockBase):
    type: Literal["list"] = "list"
    ordered: bool = False
    items: list[str] = Field(default_factory=list)


class TableBlock(BlockBase):
    type: Literal["table"] = "table"
    rows: int
    cols: int
    # 每行单元格文本,二维数组;合并单元格用 None 占位
    cells: list[list[str | None]]
    markdown: str   # 预渲染的 Markdown 表格字符串


class ImageBlock(BlockBase):
    type: Literal["image"] = "image"
    caption: str | None = None
    image_ref: str | None = None    # 提取的图片资源路径(MVP 默认 None)


Block = HeadingBlock | ParagraphBlock | ListBlock | TableBlock | ImageBlock


class HeadingTOC(BaseModel):
    """章节树节点。"""

    level: int
    text: str
    page_no: int
    children: list[HeadingTOC] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    title: str | None = None
    author: str | None = None
    pages: int = 0
    language: str | None = None
    source: str | None = None   # 原始文件名


class PageDTO(BaseModel):
    page_no: int
    blocks: list[Block] = Field(default_factory=list)


class LLMAnalysis(BaseModel):
    """LLM 分析结果占位(M2 实现)。"""

    summary: str | None = None
    keywords: list[str] = Field(default_factory=list)
    entities: dict[str, Any] = Field(default_factory=dict)
    fields: dict[str, Any] = Field(default_factory=dict)
    qa: list[dict[str, Any]] = Field(default_factory=list)


class DocumentDTO(BaseModel):
    """对齐 PRD §6.2 的完整文档结构。JSON 导出即以此序列化。"""

    metadata: DocumentMetadata
    toc: list[HeadingTOC] = Field(default_factory=list)
    pages: list[PageDTO] = Field(default_factory=list)
    analysis: LLMAnalysis = Field(default_factory=LLMAnalysis)


# ---- File DTO ----

class UploadFileDTO(BaseModel):
    """上传文件的元信息(不含字节内容)。"""

    id: str
    original_name: str
    size: int
    sha256: str | None = None
    total_pages: int | None = None
    created_at: str

    @classmethod
    def from_model(cls, upload) -> UploadFileDTO:
        return cls(
            id=upload.id,
            original_name=upload.original_name,
            size=upload.size,
            sha256=upload.sha256,
            total_pages=upload.total_pages,
            created_at=upload.created_at.isoformat() if upload.created_at else "",
        )


# ---- Task DTO ----

class TaskErrorDTO(BaseModel):
    type: str
    message: str
    page_no: int | None = None
    stage: str | None = None
    stack: str | None = None


class TaskDTO(BaseModel):
    id: str
    file_id: str
    user_id: str
    status: TaskStatus
    current_stage: TaskStage
    total_pages: int
    done_pages: int
    error: TaskErrorDTO | None = None
    retry_count: int = 0
    max_retries: int = 3

    created_at: str
    updated_at: str

    # 关联文件信息(列表/详情都常用)
    file_name: str | None = None
    file_size: int | None = None

    @classmethod
    def from_model(cls, task, file=None) -> TaskDTO:
        f = file or task.file
        return cls(
            id=task.id,
            file_id=task.file_id,
            user_id=task.user_id,
            status=task.status,
            current_stage=task.current_stage,
            total_pages=task.total_pages,
            done_pages=task.done_pages,
            error=task.error,
            retry_count=task.retry_count,
            max_retries=task.max_retries,
            created_at=task.created_at.isoformat() if task.created_at else "",
            updated_at=task.updated_at.isoformat() if task.updated_at else "",
            file_name=f.original_name if f else None,
            file_size=f.size if f else None,
        )


class TaskListDTO(BaseModel):
    items: list[TaskDTO]
    total: int


# ---- WebSocket 事件 ----

class ProgressEvent(BaseModel):
    """WS 推送的事件 schema。"""

    type: Literal["stage", "page_done", "page_error", "status", "completed", "failed"]
    task_id: str
    done_pages: int | None = None
    total_pages: int | None = None
    page_no: int | None = None
    stage: str | None = None
    status: str | None = None
    message: str | None = None
