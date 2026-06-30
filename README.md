# PDF 智能解析工具(MVP)

基于 PyMuPDF 的 PDF 流式解析骨架,实现 PRD 中 M1 范围:单文件上传 → 流式解析 → 断点续传 → 三栏预览 → TXT/MD/JSON 导出。

详细 PRD 见 [`PRD.md`](./PRD.md)。

## 技术栈

- **后端**:Python 3.11 + FastAPI + SQLAlchemy 2.0(async) + SQLite + PyMuPDF
- **前端**:React 18 + Vite + TypeScript + Tailwind + shadcn/ui + pdfjs-dist
- **任务调度**:进程内 `asyncio` + DB 状态机 + 页级落盘(断点续传)

## 快速开始

### 后端

```bash
cd backend
cp .env.example .env              # 按需修改
uv sync                           # 或:python -m venv .venv && pip install -e .
uv run uvicorn app.main:app --reload
```

访问 `http://localhost:8000/docs` 查看 API。

### 前端

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。

### Docker(可选)

```bash
docker-compose up --build
```

## 目录

```
pdftools/
├── PRD.md
├── backend/         FastAPI + PyMuPDF
└── frontend/        React + Vite
```

## MVP 范围(对齐 PRD §9 M1)

✅ 单文件上传(拖拽 + 点击)
✅ 基础解析(标题/段落/列表/表格/图片占位 + 多栏占位)
✅ 流式进度(WebSocket 推送页级进度)
✅ 断点续传(杀进程后从断点继续)
✅ 三栏预览(章节树 / 渲染内容 / pdf.js)
✅ 导出 TXT / Markdown / JSON
✅ 错误报告 + 单文件重试

🚧 M2+:OCR、LLM 摘要/抽取/问答、用户系统、批量上传、HTML/DOCX 导出(留 stub)。

## 验证清单

- [ ] 后端 `uvicorn` 起服务,`/docs` 看到全部端点
- [ ] 前端 `npm run dev`,文件列表页可拖入 PDF
- [ ] 进度页看到 `done_pages` 实时增长
- [ ] 杀掉后端再重启,任务从断点继续
- [ ] 预览页三栏正常,章节树可点击跳转
- [ ] 导出 JSON 可被 `jq` 解析
- [ ] `cd backend && uv run pytest` 通过
