"""PyMuPDF 包装:提供同步上下文管理 + 文件信息查询。

PyMuPDF 本身是同步库,在 asyncio worker 中通过 `run_in_executor` 调用,
避免阻塞事件循环。runner.py 负责调度,这里只关注解析能力。
"""

from __future__ import annotations

import hashlib
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import fitz  # PyMuPDF

from app.errors import FileLevelError, PdfToolsError
from app.errors import ErrorType


@dataclass
class FileInfo:
    page_count: int
    metadata: dict[str, str]
    sha256: str
    is_encrypted: bool


@contextmanager
def open_pdf(path: str | Path) -> Iterator[fitz.Document]:
    """以 contextmanager 形式打开 PDF,自动关闭。

    会检测加密 / 损坏,抛 FileLevelError。
    """
    doc = None
    try:
        doc = fitz.open(str(path))
        if doc.is_encrypted:
            # MVP 不解密;M2 在 API 层提示用户输入密码后调用 doc.authenticate(pw)
            raise FileLevelError(
                ErrorType.FILE_ENCRYPTED,
                f"PDF 已加密,请提供密码后重试: {path}",
                recoverable=True,
            )
        yield doc
    except FileLevelError:
        raise
    except Exception as exc:
        raise FileLevelError(
            ErrorType.FILE_CORRUPT,
            f"无法打开 PDF: {exc}",
            recoverable=False,
        ) from exc
    finally:
        if doc is not None:
            doc.close()


def compute_sha256(path: str | Path, *, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while buf := f.read(chunk):
            h.update(buf)
    return h.hexdigest()


class PdfParser:
    """同步 PDF 解析器(在 worker 线程中调用)。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileLevelError(
                ErrorType.FILE_CORRUPT,
                f"文件不存在: {path}",
                recoverable=False,
            )

    def probe(self) -> FileInfo:
        with open_pdf(self.path) as doc:
            meta = {k: (v or "") for k, v in doc.metadata.items()} if doc.metadata else {}
            return FileInfo(
                page_count=doc.page_count,
                metadata=meta,
                sha256=compute_sha256(self.path),
                is_encrypted=doc.is_encrypted,
            )

    def page_count(self) -> int:
        with open_pdf(self.path) as doc:
            return doc.page_count
