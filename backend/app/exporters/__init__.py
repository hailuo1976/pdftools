"""导出器:把 DocumentDTO 转为目标格式的字节串。

工厂模式:format 字符串 -> exporter 函数。
"""

from __future__ import annotations

from typing import Literal

from app.exporters.json_export import export_json
from app.exporters.markdown import export_markdown
from app.exporters.txt import export_txt
from app.schemas import DocumentDTO

ExportFormat = Literal["txt", "markdown", "json"]

_EXPORTERS = {
    "txt": export_txt,
    "markdown": export_markdown,
    "json": export_json,
}


def export_document(doc: DocumentDTO, fmt: ExportFormat) -> bytes:
    exporter = _EXPORTERS.get(fmt)
    if not exporter:
        raise ValueError(f"不支持的导出格式: {fmt}")
    return exporter(doc)


__all__ = ["export_document", "ExportFormat"]
