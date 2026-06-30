# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

PDF 智能解析工具 MVP:单文件上传 → PyMuPDF 解析(页级落盘) → 断点续传 → 三栏预览 → TXT/MD/JSON 导出。OCR / LLM / 用户系统为 M2+ stub,不在 MVP 范围内。

## Commands

### 后端(`cd backend`)
- `uv sync` — 安装依赖
- `uv run uvicorn app.main:app --reload` — 启动开发服务器(默认 8000,Swagger 在 `/docs`)
- `uv run pytest` — 跑全部测试(`asyncio_mode=auto`,无需 `pytest.mark.asyncio`)
- `uv run pytest tests/test_api.py::test_upload_happy_path -v` — 跑单个测试
- `uv run ruff check .` — lint(line-length=100)
- `uv run ruff check . --fix` — 自动修复

### 前端(`cd frontend`)
- `npm install` — 装依赖
- `npm run dev` — Vite dev server(默认 5173,proxy `/api` 和 `/ws` → `localhost:8000`)
- `npm run typecheck` — `tsc --noEmit`
- `npm run build` — 生产构建

### 一键启动(可选)
- `docker compose up` — 起前后端 + 卷映射

## Architecture

### 三层 + 进程内异步任务

```
FastAPI (api/)  →  SQLAlchemy 2.0 async + SQLite WAL (db.py / models.py)
                          ↓
              PyMuPDF 解析 (pipeline/)
                          ↓
         asyncio.Task + 内存 pub/sub (tasks/)
```

- 数据库是单文件 SQLite(WAL 模式),路径来自 `settings.database_path`。
- 任务执行不依赖外部 worker/Redis:`TaskRegistry` 是进程内 `dict[task_id, asyncio.Task]`,`ProgressBus` 是内存 Queue 广播。
- 单任务内按页串行(避免 SQLite 写锁竞争);跨任务用 `asyncio.Semaphore(max_concurrent_tasks)` 限流。
- PyMuPDF 的同步 I/O 通过 `loop.run_in_executor` 抛到线程池。

### 关键模块定位

| 关切点 | 位置 |
|---|---|
| FastAPI 入口 / 路由挂载 / CORS / lifespan | `backend/app/main.py` |
| 配置(pydantic-settings,`.env` 可覆盖) | `backend/app/config.py` |
| ORM:UploadFile / Task / PageResult | `backend/app/models.py` |
| Pydantic DTO(对齐 PRD §6.2 Document 结构) | `backend/app/schemas.py` |
| 错误分类枚举 + 异常层级 | `backend/app/errors.py` |
| 解析:PyMuPDF 包装 / 块识别 / 阅读顺序 / OCR stub | `backend/app/pipeline/` |
| 任务执行器(状态机 + 断点续传主循环) | `backend/app/tasks/runner.py` |
| 状态枚举 + 合法转换校验 | `backend/app/tasks/state.py` |
| 进程内任务表(取消 / 恢复事件 / 信号量) | `backend/app/tasks/registry.py` |
| 进度事件总线(WS 订阅) | `backend/app/tasks/events.py` |
| REST 端点 | `backend/app/api/{tasks,results,exports,files}.py` |
| WebSocket 进度推送 | `backend/app/api/ws.py` |
| 导出工厂(format → exporter) | `backend/app/exporters/__init__.py` |

### 任务状态机(`tasks/state.py`)

```
created → queued → parsing ⇄ paused → completed
                ↘              ↘
                 failed ←──────┘
```

- 每次转换都过 `transition()` 校验合法性 + `UPDATE` 落库。
- `failed` 是可恢复的:`POST /retry` 会回到 `queued` 并重置 `error` 字段。

### 断点续传(核心机制)

`PageResult` 主键是 `(task_id, page_no)` 联合唯一。runner 在解析前 `SELECT` 已完成页号集合,**已存在的页跳过**。所以 `Ctrl+C` 杀进程后重启,任务从上次页号继续,不会重复工作。

启动时 `TaskRegistry.resume_pending_on_startup()` 会把所有 `parsing/paused/queued` 的任务重新入队(在新进程里重跑)。

### 进度推送链路

`runner.py` 解析完一页 → `ProgressBus.publish(task_id, {type:"page_done", ...})` → `api/ws.py` 的 WS handler 把事件转发给订阅该 task 的前端 → `frontend/src/lib/ws.ts` 的 hook 更新 React state。

WS 连接建立时,handler 会**先发一个 snapshot**(当前 task 的 done/total/error),然后订阅增量,避免前端首屏空白。

### 原始 PDF 预览

`GET /api/files/{file_id}/raw` 用 `FileResponse` 流式吐字节(`inline` 内嵌渲染)。两点要点:
- **路径穿越防护**:`_resolve_safe_path` 用 `Path.resolve()` + `relative_to(upload_root)` 兜底。
- **非 ASCII 文件名**:`Content-Disposition` 用 RFC 5987 的 `filename*=UTF-8''<percent-encoded>` 形式,否则 Starlette 会用 latin-1 编码头导致 `UnicodeEncodeError`(中文名文件会崩)。

### 前端结构

- `src/lib/api.ts` — 唯一后端入口,所有 fetch 走这里,类型化端点。
- `src/lib/ws.ts` — WebSocket hook。
- `src/pages/` — 四个路由页(`/` 列表、`/tasks/:id` 进度、`/tasks/:id/preview` 预览、`/tasks/:id/export` 导出)。
- `src/components/PdfViewer.tsx` — `pdfjs-dist` 包装,**连续滚动**渲染全部页面(每页一个 canvas,`data-page-no` 标记),`scrollIntoView` 跳页。worker 通过 Vite `?url` 导入。
- `src/types/document.ts` — 与后端 `DocumentDTO` 对齐。

### 路径别名

前端 `@/` → `frontend/src/`(在 `vite.config.ts` 和 `tsconfig.json` 里配)。

## Conventions

- 后端 Python 3.11+,**所有** I/O 层 async(`async def` + `await session.execute(...)`);PyMuPDF 等同步库走 `run_in_executor`。
- ORM 字段定义在 `models.py`,对外暴露的 shape 走 `schemas.py` 的 Pydantic DTO,**不要**直接把 ORM 对象塞进响应。
- 新增端点时:路由文件放 `app/api/<resource>.py`,在 `app/api/__init__.py` 和 `app/main.py` 的 `include_router` 里注册。
- 前端向后端加端点时,**只**通过 `lib/api.ts` 调用,不要在组件里裸 fetch。
- 状态机变更必须通过 `tasks/state.py` 的 `transition()`,不要绕过它直接 `UPDATE status`。

## Testing

- `backend/tests/fixtures/` 下放样例 PDF(通过 `conftest.py` 的 `sample_pdf_path` fixture 引用)。
- `conftest.py` 用 session-scoped 环境变量隔离测试 DB 与上传目录,并强制重载 `app.config` / `app.db` 模块。
- 测试用例分三类:`test_parser.py`(解析层断言页数/块类型)、`test_pipeline.py`(解析→落库→状态机)、`test_api.py`(上传→入队→导出 happy path)。

## Gotchas

- **React StrictMode 双挂载**:dev 模式下 effect 会 mount→unmount→remount。`PdfViewer` 的 `useEffect` 必须用 `cancelled` flag 守护,否则 pdf.js worker 会在第一次 unmount 时被 destroy,第二次 mount 的 promise 就 reject(`Worker was destroyed`)。
- **SQLite + pytest-asyncio**:测试 DB 用 WAL 时要注意连接关闭顺序,`conftest.py` 已处理。
- **PyMuPDF 同步**:任何在 async 代码里调 `fitz` 的地方都要 `run_in_executor`,否则会阻塞事件循环。
- **任务恢复语义**:`resume_pending_on_startup` 会重新执行 `parsing` 状态的任务,但因为断点续传机制,已完成的页不会重复处理 —— 这是设计上的自洽。
