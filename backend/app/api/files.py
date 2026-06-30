"""原始 PDF 文件访问端点。

- GET /api/files/{file_id}/raw  流式返回原始 PDF 字节
- GET /api/files/{file_id}/meta  返回文件元信息(供前端拼装下载链接等)

设计要点:
- 用 FileResponse 让 Uvicorn 以 sendfile(零拷贝)方式吐字节,不占内存。
- 严格校验 file_id 存在 + 存储路径在允许的上传根目录内(防穿越)。
- Content-Disposition 用 inline 让浏览器内嵌预览(pdf.js 直接 fetch)。
"""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db import SessionLocal, get_session
from app.models import UploadFile
from app.schemas import UploadFileDTO

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/files", tags=["files"])

# PDF 的统一 MIME(对 pdf.js 与浏览器都友好)
_PDF_MEDIA_TYPE = "application/pdf"


def _content_disposition_header(filename: str) -> str:
    """构造兼容非 ASCII 文件名的 Content-Disposition 头。

    采用 RFC 5987 的 `filename*=UTF-8''<percent-encoded>` 形式,
    使含中文等非 latin-1 字符的文件名不会让 Starlette 抛 UnicodeEncodeError。
    """
    # 同时提供 ASCII 兜底与 UTF-8 编码版,兼容老旧客户端
    fallback = filename.encode("ascii", "ignore").decode("ascii") or "file.pdf"
    quoted = quote(filename, safe="")
    return f"inline; filename=\"{fallback}\"; filename*=UTF-8''{quoted}"


def _resolve_safe_path(stored_path: str) -> Path:
    """解析存储路径,确保它在上传根目录之内(防止 ../../etc/passwd 之类穿越)。"""
    root = settings.upload_path.resolve()
    try:
        p = Path(stored_path).resolve()
    except (OSError, ValueError) as e:
        raise HTTPException(status_code=404, detail="文件路径无效") from e
    try:
        p.relative_to(root)
    except ValueError:
        # 不在上传根目录:可能是历史遗留路径或非法请求
        raise HTTPException(status_code=404, detail="文件不存在")
    if not p.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return p


@router.get("/{file_id}/raw")
async def get_raw_file(file_id: str) -> FileResponse:
    """流式返回原始 PDF 字节(供 pdf.js 预览或浏览器下载)。"""
    async with SessionLocal() as session:
        result = await session.execute(
            select(UploadFile).where(UploadFile.id == file_id)
        )
        upload: UploadFile | None = result.scalar_one_or_none()

    if upload is None:
        raise HTTPException(status_code=404, detail="文件不存在")

    path = _resolve_safe_path(upload.stored_path)

    # inline 让浏览器/pdf.js 直接内嵌渲染;filename 通过 RFC 5987 编码,
    # 避免含中文等非 ASCII 字符时 Starlette 编码 latin-1 失败。
    return FileResponse(
        path=str(path),
        media_type=_PDF_MEDIA_TYPE,
        headers={
            "Content-Disposition": _content_disposition_header(upload.original_name),
            # 静态资源可被前端缓存(同一 file_id 内容不变)
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.get("/{file_id}/meta", response_model=UploadFileDTO)
async def get_file_meta(
    file_id: str, session: SessionLocal = Depends(get_session)
) -> UploadFileDTO:
    """返回文件元信息(不含字节)。"""
    result = await session.execute(
        select(UploadFile).where(UploadFile.id == file_id)
    )
    upload: UploadFile | None = result.scalar_one_or_none()
    if upload is None:
        raise HTTPException(status_code=404, detail="文件不存在")
    return UploadFileDTO.from_model(upload)
