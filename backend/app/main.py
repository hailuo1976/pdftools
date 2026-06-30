"""FastAPI 入口:组装路由、启动建表、CORS。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import exports, files, results, tasks, ws
from app.config import settings
from app.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动:建表 + 恢复未完成任务(留到 registry 实现)
    await init_db()
    # 触发任务模块的恢复逻辑(如果存在)
    from app.tasks import registry  # noqa: WPS433

    await registry.task_registry.resume_pending_on_startup()
    yield
    # 关闭:取消所有在跑任务
    await registry.task_registry.shutdown_all()


app = FastAPI(
    title="PDF 智能解析工具",
    version=__version__,
    description="MVP:上传 → 流式解析 → 断点续传 → 三栏预览 → 导出",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


# 路由挂载
app.include_router(tasks.router)
app.include_router(results.router)
app.include_router(exports.router)
app.include_router(files.router)
app.include_router(ws.router)
