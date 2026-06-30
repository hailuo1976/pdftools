"""Markdown 导出:用标题层级 + 表格 + 列表。"""

from __future__ import annotations

from app.schemas import DocumentDTO


def export_markdown(doc: DocumentDTO) -> bytes:
    parts: list[str] = []
    meta = doc.metadata
    if meta.title:
        parts.append(f"# {meta.title}\n")
    if meta.pages:
        parts.append(f"> 共 {meta.pages} 页\n")

    for page in doc.pages:
        parts.append(f'\n<a id="page-{page.page_no}"></a>\n')
        for block in page.blocks:
            t = block.get("type")
            if t == "heading":
                level = block.get("level", 4)
                level = max(1, min(6, level + 1))  # 文档标题已占 H1,正文降一级
                parts.append(f"{'#' * level} {block.get('text', '')}\n")
            elif t == "paragraph":
                parts.append(f"{block.get('text', '')}\n")
            elif t == "list":
                items = block.get("items") or []
                ordered = block.get("ordered", False)
                for i, it in enumerate(items, 1):
                    if ordered:
                        parts.append(f"{i}. {it}")
                    else:
                        parts.append(f"- {it}")
                parts.append("")
            elif t == "table":
                md = block.get("markdown", "")
                if md:
                    parts.append(md + "\n")
            elif t == "image":
                cap = block.get("caption") or "图片"
                ref = block.get("image_ref") or ""
                parts.append(f"![{cap}]({ref})\n")

    return "\n".join(parts).encode("utf-8")
