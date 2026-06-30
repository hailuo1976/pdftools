"""ORM 模型,对齐 PRD §6 数据模型。

三张表:
- UploadFile:上传的原始 PDF
- Task:解析任务(状态机载体)
- PageResult:单页解析结果,主键 (task_id, page_no) —— 断点续传的核心
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TaskStatus(str, enum.Enum):
    """任务状态机枚举(对齐 PRD §5.2)。"""

    CREATED = "created"      # 已创建,未入队
    QUEUED = "queued"        # 已入队等待 worker
    PARSING = "parsing"      # 解析中
    PAUSED = "paused"        # 用户暂停或系统暂停
    COMPLETED = "completed"  # 全部完成
    FAILED = "failed"        # 失败


class TaskStage(str, enum.Enum):
    """任务当前阶段(对齐 PRD §3.4.1)。"""

    UPLOAD = "upload"
    PARSE = "parse"
    OCR = "ocr"
    LLM = "llm"
    EXPORT = "export"
    DONE = "done"


class UploadFile(Base):
    __tablename__ = "upload_files"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    original_name: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    total_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    tasks: Mapped[list[Task]] = relationship(back_populates="file", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    file_id: Mapped[str] = mapped_column(ForeignKey("upload_files.id", ondelete="CASCADE"), index=True)
    # MVP 单租户,固定 local;M2 引入用户系统后改为外键
    user_id: Mapped[str] = mapped_column(String(64), default="local")

    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus), default=TaskStatus.CREATED, index=True
    )
    current_stage: Mapped[TaskStage] = mapped_column(
        Enum(TaskStage), default=TaskStage.UPLOAD
    )

    total_pages: Mapped[int] = mapped_column(Integer, default=0)
    done_pages: Mapped[int] = mapped_column(Integer, default=0)

    # JSON 错误对象: {type, message, page_no?, stage, stack?}
    error: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    file: Mapped[UploadFile] = relationship(back_populates="tasks")
    pages: Mapped[list[PageResult]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class PageResult(Base):
    """单页解析结果。

    主键 (task_id, page_no):runner 解析每页前先查存在性,已存在则跳过 —— 断点续传。
    """

    __tablename__ = "page_results"
    __table_args__ = (UniqueConstraint("task_id", "page_no", name="uq_task_page"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    page_no: Mapped[int] = mapped_column(Integer)  # 0-indexed
    # JSON:List[BlockDTO],对齐 PRD §6.2 的 blocks
    blocks: Mapped[list] = mapped_column(JSON, default=list)
    # 页级错误:若该页解析失败,这里存错误对象,不阻断后续页
    page_error: Mapped[dict | None] = mapped_column(JSON, default=None, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    task: Mapped[Task] = relationship(back_populates="pages")
