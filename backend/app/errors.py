"""错误分类(对齐 PRD §3.7.1)。"""

from __future__ import annotations

import enum
import traceback
from typing import Any


class ErrorType(str, enum.Enum):
    # 文件级
    FILE_CORRUPT = "file_corrupt"
    FILE_ENCRYPTED = "file_encrypted"
    FILE_TOO_LARGE = "file_too_large"
    UNSUPPORTED_FORMAT = "unsupported_format"
    # 页级
    PAGE_PARSE_FAILED = "page_parse_failed"
    OCR_FAILED = "ocr_failed"
    # LLM(M2)
    LLM_TIMEOUT = "llm_timeout"
    LLM_RATE_LIMIT = "llm_rate_limit"
    LLM_QUOTA = "llm_quota"
    # 系统
    SYSTEM_ERROR = "system_error"
    UNKNOWN = "unknown"


class PdfToolsError(Exception):
    """业务异常基类,带 type 与上下文。"""

    def __init__(
        self,
        type_: ErrorType,
        message: str,
        *,
        page_no: int | None = None,
        stage: str | None = None,
        recoverable: bool = True,
    ) -> None:
        super().__init__(message)
        self.type = type_
        self.message = message
        self.page_no = page_no
        self.stage = stage
        self.recoverable = recoverable

    def to_dict(self, *, include_stack: bool = False) -> dict[str, Any]:
        d: dict[str, Any] = {
            "type": self.type.value,
            "message": self.message,
            "page_no": self.page_no,
            "stage": self.stage,
            "recoverable": self.recoverable,
        }
        if include_stack:
            d["stack"] = "".join(traceback.format_exception(type(self), self, self.__traceback__))
        return d


class FileLevelError(PdfToolsError):
    """整文件不可解析,应将任务标记为 failed。"""


class PageLevelError(PdfToolsError):
    """单页失败,跳过该页继续后续页。"""


class SystemLevelError(PdfToolsError):
    """OOM/磁盘满等,任务标记为 paused 等待人工介入。"""


def classify_unknown(exc: Exception, *, stage: str | None = None) -> PdfToolsError:
    """把任意异常包装成结构化错误。"""
    return PdfToolsError(
        ErrorType.UNKNOWN,
        f"{type(exc).__name__}: {exc}",
        stage=stage,
        recoverable=False,
    )
