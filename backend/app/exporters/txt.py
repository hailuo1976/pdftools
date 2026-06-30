"""纯文本导出:按页分隔,每页用 # 间隔。"""

from __future__ import annotations

from app.schemas import DocumentDTO


def export_txt(doc: DocumentDTO) -> bytes:
    parts: list[str] = []
    meta = doc.metadata
    if meta.title:
        parts.append(f"# {meta.title}")
        parts.append("")
    if meta.pages:
        parts.append(f"(共 {meta.pages} 页)")
        parts.append("")

    for page in doc.pages:
        parts.append(f"\n----- Page {page.page_no + 1} -----\n")
        for block in page.blocks:
            t = block.get("type")
            if t == "heading":
                parts.append(block.get("text", ""))
            elif t == "paragraph":
                parts.append(block.get("text", ""))
            elif t == "list":
                items = block.get("items") or []
                parts.extend(f"  • {it}" for it in items)
            elif t == "table":
                # 表格直接用 markdown 文本(够纯文本用)
                parts.append(block.get("markdown", ""))
            elif t == "image":
                cap = block.get("caption")
                if cap:
                    parts.append(f"[图] {cap}")
                else:
                    parts.append("[图]")
            parts.append("")

    return "\n".join(parts).encode("utf-8")
