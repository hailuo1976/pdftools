"""解析器单测(无样例 PDF 时自动跳过)。"""

from __future__ import annotations

import pytest

from app.pipeline.parser import PdfParser
from app.pipeline.structure import extract_blocks, has_text_layer


def test_parser_probe_nonexistent():
    p = PdfParser("/nonexistent/file.pdf")
    with pytest.raises(Exception):
        p.probe()


@pytest.mark.skipif(
    pytest.importorskip("fitz", reason="PyMuPDF 未安装"),
    reason="需要样例 PDF",
)
def test_parse_sample(sample_pdf_path):
    if sample_pdf_path is None or not sample_pdf_path.exists():
        pytest.skip("未提供样例 PDF,跳过")

    parser = PdfParser(sample_pdf_path)
    info = parser.probe()
    assert info.page_count > 0
    assert info.sha256 and len(info.sha256) == 64

    # 用 fitz 直接打开校验结构识别
    import fitz

    with fitz.open(str(sample_pdf_path)) as doc:
        page = doc.load_page(0)
        assert has_text_layer(page) in (True, False)
        blocks = extract_blocks(page, 0)
        assert isinstance(blocks, list)
        # 每个块都有 type 字段
        for b in blocks:
            assert "type" in b
            assert b["type"] in {"heading", "paragraph", "list", "table", "image"}
