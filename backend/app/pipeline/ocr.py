"""OCR 兜底接口(M2 实现)。

MVP 阶段只声明接口签名,实际调用时 raise NotImplementedError。
当 structure.has_text_layer(page) 返回 False 时,runner 会调用此函数。
"""

from __future__ import annotations

from typing import Any

import fitz

from app.errors import ErrorType, PageLevelError


async def recognize(page: fitz.Page, page_no: int) -> list[dict[str, Any]]:
    """对扫描页面执行 OCR,返回 blocks 列表。

    M2 路线:
        - Tesseract(pytesseract):开源,中英支持
        - PaddleOCR:中文准确率更高
        - 云服务 OCR(Aliyun / 腾讯)
    """
    raise PageLevelError(
        ErrorType.OCR_FAILED,
        f"OCR 未实现(M2 范围)。page_no={page_no}",
        page_no=page_no,
        stage="ocr",
        recoverable=False,
    )
