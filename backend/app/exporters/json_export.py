"""JSON 导出:直接以 DocumentDTO 序列化(对齐 PRD §6.2)。"""

from __future__ import annotations

from app.schemas import DocumentDTO


def export_json(doc: DocumentDTO) -> bytes:
    return doc.model_dump_json(indent=2, exclude_none=True).encode("utf-8")
