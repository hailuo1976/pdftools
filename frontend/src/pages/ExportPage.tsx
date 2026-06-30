import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import { Button, Card } from "@/components/ui";

export function ExportPage() {
  const { id } = useParams<{ id: string }>();
  const [format, setFormat] = useState<"txt" | "markdown" | "json">("json");

  return (
    <div className="mx-auto max-w-2xl space-y-6 p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">导出结果</h2>
        <Link to={`/tasks/${id}/preview`}>
          <Button variant="ghost" size="sm">返回预览</Button>
        </Link>
      </div>

      <Card className="space-y-4 p-6">
        <div>
          <div className="mb-2 text-sm font-medium">选择格式</div>
          <div className="flex gap-2">
            {([
              { v: "txt", label: "TXT", desc: "纯文本" },
              { v: "markdown", label: "Markdown", desc: "标题/表格/列表" },
              { v: "json", label: "JSON", desc: "完整结构化对象" },
            ] as const).map((opt) => (
              <button
                key={opt.v}
                onClick={() => setFormat(opt.v)}
                className={`flex-1 rounded-lg border p-4 text-left ${
                  format === opt.v
                    ? "border-primary bg-accent"
                    : "border-border hover:bg-accent/50"
                }`}
              >
                <div className="text-sm font-semibold">{opt.label}</div>
                <div className="text-xs text-muted-foreground">{opt.desc}</div>
              </button>
            ))}
          </div>
        </div>

        <a href={id ? api.exportUrl(id, format) : undefined}>
          <Button className="w-full">下载 {format.toUpperCase()}</Button>
        </a>
      </Card>

      <Card className="p-4">
        <div className="text-xs text-muted-foreground">
          批量打包(ZIP)、HTML / DOCX 导出在 M2+ 阶段提供。
        </div>
      </Card>
    </div>
  );
}
