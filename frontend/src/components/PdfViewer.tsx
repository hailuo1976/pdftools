// pdf.js 包装:连续滚动渲染 PDF 全部页面,并支持跳转到指定页。

import { useEffect, useRef, useState } from "react";
import * as pdfjsLib from "pdfjs-dist";
import PdfWorker from "pdfjs-dist/build/pdf.worker.min.mjs?url";

// 配置 worker(通过 Vite ?url 导入)
pdfjsLib.GlobalWorkerOptions.workerSrc = PdfWorker;

interface Props {
  url: string;
  pageNo?: number; // 1-indexed,跳转到该页
}

export function PdfViewer({ url, pageNo = 1 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [doc, setDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 加载文档
  useEffect(() => {
    let cancelled = false;
    let task: pdfjsLib.PDFDocumentLoadingTask | null = null;
    setLoading(true);
    setError(null);
    task = pdfjsLib.getDocument(url);
    task.promise
      .then((d) => {
        if (cancelled) {
          d.destroy();
          return;
        }
        setDoc(d);
        setTotalPages(d.numPages);
        setLoading(false);
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : String(e));
        setLoading(false);
      });
    return () => {
      cancelled = true;
      task?.destroy();
    };
  }, [url]);

  // 渲染所有页
  useEffect(() => {
    if (!doc || !containerRef.current) return;
    const container = containerRef.current;
    let cancelled = false;
    const renders: Array<() => void> = [];
    const cleanups: Array<() => void> = [];

    (async () => {
      for (let i = 1; i <= doc.numPages; i++) {
        if (cancelled || !containerRef.current) return;
        try {
          const page = await doc.getPage(i);
          if (cancelled) return;
          const viewport = page.getViewport({ scale: 1.2 });
          const canvas = document.createElement("canvas");
          canvas.dataset.pageNo = String(i);
          canvas.className = "rounded shadow mb-3";
          canvas.width = viewport.width;
          canvas.height = viewport.height;
          container.appendChild(canvas);
          const ctx = canvas.getContext("2d");
          if (!ctx) continue;
          const renderTask = page.render({
            canvasContext: ctx,
            viewport,
            canvas,
          } as any);
          renders.push(() => renderTask.cancel());
        } catch (e) {
          if (!cancelled) {
            setError(e instanceof Error ? e.message : String(e));
          }
        }
      }
    })();

    return () => {
      cancelled = true;
      renders.forEach((r) => r());
      cleanups.forEach((c) => c());
      // 清空容器
      while (container.firstChild) {
        container.removeChild(container.firstChild);
      }
    };
  }, [doc]);

  // 跳页:把目标 canvas 滚到可视区
  useEffect(() => {
    if (!containerRef.current || !totalPages) return;
    const target = pageNo;
    const canvas = containerRef.current.querySelector(
      `canvas[data-page-no="${target}"]`,
    ) as HTMLCanvasElement | null;
    canvas?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [pageNo, totalPages]);

  if (loading) {
    return <div className="p-12 text-center text-muted-foreground">加载 PDF...</div>;
  }
  if (error) {
    return (
      <div className="p-12 text-center text-destructive">
        PDF 加载失败: {error}
      </div>
    );
  }
  return (
    <div className="flex flex-col items-center overflow-auto p-4">
      <div className="mb-2 text-xs text-muted-foreground">
        共 {totalPages} 页
      </div>
      <div ref={containerRef} className="flex flex-col items-center" />
    </div>
  );
}
