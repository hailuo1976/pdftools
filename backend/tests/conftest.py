"""pytest 公共 fixture。"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
import pytest_asyncio


# 在导入 app 之前切换到临时数据库 + 临时上传目录
@pytest.fixture(scope="session", autouse=True)
def _isolate_env(tmp_path_factory):
    tmp_root = tmp_path_factory.mktemp("pdftools_test")
    db_path = tmp_root / "test.db"
    upload_dir = tmp_root / "uploads"
    upload_dir.mkdir()

    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path}"
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    os.environ["MAX_CONCURRENT_TASKS"] = "2"

    # 重置 settings 单例
    from importlib import reload

    from app import config as config_module
    reload(config_module)
    from app import db as db_module
    reload(db_module)

    yield

    shutil.rmtree(tmp_root, ignore_errors=True)


@pytest.fixture
def sample_pdf_path() -> Path | None:
    """样例 PDF:放一份到 backend/tests/fixtures/ 下,文件名 sample.pdf。"""
    p = Path(__file__).parent / "fixtures" / "sample.pdf"
    return p if p.exists() else None
