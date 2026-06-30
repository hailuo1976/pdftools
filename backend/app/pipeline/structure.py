"""块级结构识别。

MVP 策略(启发式 + PyMuPDF 内建能力):
- heading:    字号 ≥ 某阈值 且 文本较短 且 不以句号结尾
- paragraph:  多行连续文本
- list:       行首匹配 [•○▪-\\d\\)] 模式
- table:      使用 page.find_tables() 拿到的单元格
- image:      page.get_images() / get_image_bboxs()

坐标统一用 PDF 点(origin top-left),导出 JSON 时透传。
"""

from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

import fitz

from app.schemas import (
    BBox,
    HeadingBlock,
    ImageBlock,
    ListBlock,
    ParagraphBlock,
    TableBlock,
)

# 启发式阈值:超过此字号视为潜在标题
_HEADING_MIN_SIZE = 13.0
# 标题文本长度上限
_HEADING_MAX_LEN = 120
# 列表项前缀模式
_LIST_ITEM_RE = re.compile(
    r"^\s*(?:"
    r"[•○▪◆\-\*]"            # 无序
    r"|"
    r"\d+[.)\]]"              # 1. / 1) / 1]
    r"|"
    r"[a-zA-Z][.)\]]"         # a. / A)
    r")\s+(.+)"
)


def _bbox_from_rect(rect: fitz.Rect) -> BBox:
    return BBox(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1)


def _extract_heading(block: dict[str, Any], page_no: int) -> HeadingBlock | None:
    """启发式:从 text block 中识别标题。"""
    lines = [ln for ln in block.get("lines", []) if ln.get("spans")]
    if not lines:
        return None
    # 取最大字号
    max_size = 0.0
    text_parts: list[str] = []
    for line in lines:
        for span in line["spans"]:
            max_size = max(max_size, span.get("size", 0))
            if span.get("text"):
                text_parts.append(span["text"])
    text = "".join(text_parts).strip()
    if not text or len(text) > _HEADING_MAX_LEN:
        return None
    if max_size < _HEADING_MIN_SIZE:
        return None
    # 标题不以句号/冒号结尾
    if text[-1] in "。.;；:：":
        return None
    # 推断层级:字号越大级别越高(粗略)
    if max_size >= 20:
        level = 1
    elif max_size >= 17:
        level = 2
    elif max_size >= 15:
        level = 3
    else:
        level = 4
    bbox = block.get("bbox")
    return HeadingBlock(
        type="heading",
        page_no=page_no,
        level=level,
        text=text,
        bbox=_bbox_from_rect(fitz.Rect(bbox)) if bbox else None,
        extra={"font_size": max_size},
    )


def _extract_list_items(text: str, page_no: int, bbox) -> ListBlock | None:
    items: list[str] = []
    for line in text.splitlines():
        m = _LIST_ITEM_RE.match(line)
        if m:
            # 正则只有 1 个捕获组(末尾的 (.+))
            items.append(m.group(1).strip())
    if not items:
        return None
    return ListBlock(
        type="list",
        page_no=page_no,
        items=items,
        ordered=False,  # MVP 不细究有序/无序
        bbox=_bbox_from_rect(fitz.Rect(bbox)) if bbox else None,
    )


def _extract_tables(page: fitz.Page, page_no: int) -> list[TableBlock]:
    blocks: list[TableBlock] = []
    try:
        tables = page.find_tables()
    except Exception:
        return blocks
    for tbl in tables:
        try:
            rows_data: list[list[str | None]] = []
            cells = tbl.cells   # list[(x0, y0, x1, y1), ...] or None
            if not cells:
                continue
            # 通过 extract() 拿到二维文本
            extracted = tbl.extract()
            n_rows = len(extracted)
            n_cols = max((len(r) for r in extracted), default=0)
            if n_rows == 0 or n_cols == 0:
                continue
            for row in extracted:
                # 补齐列数
                padded = list(row) + [None] * (n_cols - len(row))
                rows_data.append([str(c).strip() if c else None for c in padded])
            # 渲染 Markdown
            md_rows = []
            if rows_data:
                header = rows_data[0]
                md_rows.append("| " + " | ".join(c or "" for c in header) + " |")
                md_rows.append("| " + " | ".join("---" for _ in header) + " |")
                for row in rows_data[1:]:
                    md_rows.append("| " + " | ".join(c or "" for c in row) + " |")
            blocks.append(
                TableBlock(
                    type="table",
                    page_no=page_no,
                    rows=n_rows,
                    cols=n_cols,
                    cells=rows_data,
                    markdown="\n".join(md_rows),
                    bbox=_bbox_from_rect(tbl.bbox) if tbl.bbox else None,
                )
            )
        except Exception:
            continue
    return blocks


def _extract_images(page: fitz.Page, page_no: int) -> list[ImageBlock]:
    blocks: list[ImageBlock] = []
    try:
        image_info = page.get_image_info(xrefs=True)
    except Exception:
        return blocks
    for img in image_info:
        bbox = img.get("bbox")
        xref = img.get("xref")
        # 尝试在图片附近找图注(Fig./图 x)
        caption = None
        try:
            if bbox:
                below = fitz.Rect(bbox) + (0, fitz.Rect(bbox).height * 0.1, 0, fitz.Rect(bbox).height * 0.6)
                text = page.get_textbox(below).strip()
                if text and re.match(r"^(图|Fig\.?)", text, re.IGNORECASE):
                    caption = text[:200]
        except Exception:
            pass
        blocks.append(
            ImageBlock(
                type="image",
                page_no=page_no,
                caption=caption,
                image_ref=f"xref:{xref}" if xref else None,
                bbox=_bbox_from_rect(fitz.Rect(bbox)) if bbox else None,
            )
        )
    return blocks


def extract_blocks(page: fitz.Page, page_no: int) -> list[dict[str, Any]]:
    """提取一页的所有 block,返回 dict 列表(尚未排序)。

    返回 dict 而非 Pydantic 实例,便于 JSON 序列化落库;runner 在导出时再校验。
    """
    out: list[dict[str, Any]] = []

    # 文本块
    try:
        page_dict = page.get_text("dict")
    except Exception:
        page_dict = {"blocks": []}

    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:   # 0=text, 1=image
            continue
        # 优先识别标题
        heading = _extract_heading(block, page_no)
        if heading:
            out.append(heading.model_dump())
            continue
        # 收集本块文本
        text_parts: list[str] = []
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span.get("text"):
                    text_parts.append(span["text"])
            text_parts.append("\n")
        text = "".join(text_parts).strip()
        if not text:
            continue
        # 列表?
        lst = _extract_list_items(text, page_no, block.get("bbox"))
        if lst:
            out.append(lst.model_dump())
            continue
        # 段落
        bbox = block.get("bbox")
        out.append(
            ParagraphBlock(
                type="paragraph",
                page_no=page_no,
                text=text,
                bbox=_bbox_from_rect(fitz.Rect(bbox)) if bbox else None,
            ).model_dump()
        )

    # 表格
    out.extend(t.model_dump() for t in _extract_tables(page, page_no))
    # 图片
    out.extend(t.model_dump() for t in _extract_images(page, page_no))

    return out


def has_text_layer(page: fitz.Page) -> bool:
    """页面是否有文本层(用于决定是否需要 OCR 兜底)。"""
    try:
        return len(page.get_text("text").strip()) > 0
    except Exception:
        return False
