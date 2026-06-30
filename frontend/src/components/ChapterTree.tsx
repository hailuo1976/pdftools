// 章节树:从 DocumentDTO.toc 渲染嵌套结构。

import type { HeadingTOC } from "@/types/document";
import { cn } from "@/lib/utils";

interface Props {
  toc: HeadingTOC[];
  activePageNo?: number;
  onSelect?: (pageNo: number) => void;
}

export function ChapterTree({ toc, activePageNo, onSelect }: Props) {
  if (toc.length === 0) {
    return (
      <div className="px-3 py-4 text-xs text-muted-foreground">
        未识别到章节标题
      </div>
    );
  }
  return (
    <ul className="space-y-0.5 py-2 text-sm">
      {toc.map((h, i) => (
        <TreeItem key={i} node={h} depth={0} activePageNo={activePageNo} onSelect={onSelect} />
      ))}
    </ul>
  );
}

function TreeItem({
  node,
  depth,
  activePageNo,
  onSelect,
}: {
  node: HeadingTOC;
  depth: number;
  activePageNo?: number;
  onSelect?: (pageNo: number) => void;
}) {
  const active = activePageNo === node.page_no;
  return (
    <>
      <li>
        <button
          onClick={() => onSelect?.(node.page_no)}
          className={cn(
            "w-full truncate rounded px-2 py-1 text-left hover:bg-accent",
            active && "bg-accent font-medium"
          )}
          style={{ paddingLeft: `${depth * 12 + 8}px` }}
          title={node.text}
        >
          <span className="text-muted-foreground mr-1">H{node.level}</span>
          {node.text}
        </button>
      </li>
      {node.children.length > 0 && (
        <ul className="space-y-0.5">
          {node.children.map((child, i) => (
            <TreeItem
              key={i}
              node={child}
              depth={depth + 1}
              activePageNo={activePageNo}
              onSelect={onSelect}
            />
          ))}
        </ul>
      )}
    </>
  );
}
