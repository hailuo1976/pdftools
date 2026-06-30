// 渲染结构化内容:把 Block 列表转为可视化元素。

import type { Block, PageDTO } from "@/types/document";
import { cn } from "@/lib/utils";

interface Props {
  pages: PageDTO[];
  activePageNo?: number;
  onBlockClick?: (pageNo: number) => void;
}

export function RenderedContent({ pages, activePageNo, onBlockClick }: Props) {
  if (pages.length === 0) {
    return (
      <div className="p-12 text-center text-muted-foreground">无内容</div>
    );
  }
  return (
    <div className="space-y-6 p-6">
      {pages.map((page) => (
        <div
          key={page.page_no}
          id={`content-page-${page.page_no}`}
          className={cn(
            "rounded-lg border bg-background",
            activePageNo === page.page_no && "ring-2 ring-primary/40"
          )}
          data-page-no={page.page_no}
        >
          <div className="flex items-center justify-between border-b bg-muted/40 px-4 py-1.5 text-xs text-muted-foreground">
            <span>第 {page.page_no + 1} 页</span>
            <span>{page.blocks.length} 个块</span>
          </div>
          <div className="space-y-3 p-4">
            {page.blocks.map((b, i) => (
              <BlockView key={i} block={b} onClick={() => onBlockClick?.(page.page_no)} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function BlockView({ block, onClick }: { block: Block; onClick?: () => void }) {
  switch (block.type) {
    case "heading": {
      const sizes = ["text-2xl", "text-xl", "text-lg", "text-base", "text-base", "text-sm"];
      const cls = sizes[Math.min(block.level - 1, 5)];
      return (
        <div className={cn("cursor-pointer font-semibold hover:bg-accent/40", cls)} onClick={onClick}>
          {block.text}
        </div>
      );
    }
    case "paragraph":
      return (
        <p
          className="cursor-pointer whitespace-pre-wrap leading-relaxed hover:bg-accent/40"
          onClick={onClick}
        >
          {block.text}
        </p>
      );
    case "list": {
      return (
        <ul className="ml-6 list-disc space-y-1 text-sm">
          {block.items.map((it, i) => (
            <li key={i} className="cursor-pointer hover:bg-accent/40" onClick={onClick}>
              {it}
            </li>
          ))}
        </ul>
      );
    }
    case "table":
      return (
        <pre
          className="overflow-x-auto rounded bg-muted/40 p-3 text-xs cursor-pointer hover:bg-accent/40"
          onClick={onClick}
        >
          {block.markdown}
        </pre>
      );
    case "image":
      return (
        <div className="rounded border border-dashed p-4 text-center text-xs text-muted-foreground">
          [图片{block.caption ? ` · ${block.caption}` : ""}]
        </div>
      );
    default:
      return null;
  }
}
