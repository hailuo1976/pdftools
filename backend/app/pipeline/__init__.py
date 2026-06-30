"""解析 pipeline。

- parser:     PyMuPDF 包装
- structure:  块级识别
- reading_order: 多栏阅读顺序
- ocr:        OCR 兜底(stub)
"""

from app.pipeline.parser import PdfParser, open_pdf
from app.pipeline.structure import extract_blocks
from app.pipeline.reading_order import sort_reading_order
from app.pipeline.ocr import recognize as ocr_recognize

__all__ = [
    "PdfParser",
    "open_pdf",
    "extract_blocks",
    "sort_reading_order",
    "ocr_recognize",
]
