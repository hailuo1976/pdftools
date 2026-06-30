import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import type { DocumentDTO, TaskDTO } from "@/types/document";
import { ChapterTree } from "@/components/ChapterTree";
import { RenderedContent } from "@/components/RenderedContent";
import { PdfViewer } from "@/components/PdfViewer";
import { Button } from "@/components/ui";

export function PreviewPage() {
  const { id } = useParams<{ id: string }>();
  const [doc, setDoc] = useState<DocumentDTO | null>(null);
  const [task, setTask] = useState<TaskDTO | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activePageNo, setActivePageNo] = useState<number | undefined>();

  useEffect(() => {
    if (!id) return;
    Promise.all([api.getDocument(id), api.getTask(id)])
      .then(([d, t]) => {
        setDoc(d);
        setTask(t);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, [id]);

  // 由 task.file_id 拼装原始 PDF 的访问 URL
  const pdfUrl = task?.file_id ? api.rawFileUrl(task.file_id) : null;

  if (error) {
    return <div className="p-12 text-center text-destructive">加载失败: {error}</div>;
  }
  if (!doc) {
    return <div className="p-12 text-center text-muted-foreground">加载中...</div>;
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b px-6 py-2">
        <div className="text-sm font-medium">
          {doc.metadata.source} · 共 {doc.metadata.pages} 页 · {doc.toc.length} 个章节
        </div>
        <div className="flex gap-2">
          <Link to={`/tasks/${id}`}>
            <Button variant="ghost" size="sm">进度</Button>
          </Link>
          <Link to={`/tasks/${id}/export`}>
            <Button size="sm">导出</Button>
          </Link>
        </div>
      </header>
      <div className="grid flex-1 grid-cols-preview-3 overflow-hidden">
        <aside className="overflow-auto border-r bg-muted/30">
          <div className="border-b px-3 py-2 text-xs font-medium uppercase text-muted-foreground">
            章节树
          </div>
          <ChapterTree
            toc={doc.toc}
            activePageNo={activePageNo}
            onSelect={(n) => {
              setActivePageNo(n);
              document
                .getElementById(`content-page-${n}`)
                ?.scrollIntoView({ behavior: "smooth", block: "start" });
            }}
          />
        </aside>
        <section className="overflow-auto">
          <RenderedContent
            pages={doc.pages}
            activePageNo={activePageNo}
            onBlockClick={(n) => setActivePageNo(n)}
          />
        </section>
        <aside className="overflow-auto border-l bg-muted/30">
          <div className="border-b px-3 py-2 text-xs font-medium uppercase text-muted-foreground">
            原始 PDF
          </div>
          {pdfUrl ? (
            <PdfViewer url={pdfUrl} pageNo={(activePageNo ?? 0) + 1} />
          ) : (
            <div className="p-8 text-center text-xs text-muted-foreground">
              原始 PDF 预览需要后端暴露 <code>/api/files/&#123;id&#125;/raw</code> 端点(M2)。
              <br />
              MVP 阶段仅提供结构化渲染。
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
