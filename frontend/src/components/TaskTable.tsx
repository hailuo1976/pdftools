// 任务表格:展示状态、进度、操作。

import { Link } from "react-router-dom";
import type { TaskDTO, TaskStatus } from "@/types/document";
import { api } from "@/lib/api";
import { Badge, Button, Progress } from "@/components/ui";
import { formatBytes, formatTime } from "@/lib/utils";

const STATUS_BADGE: Record<TaskStatus, { color: "default" | "info" | "warning" | "success" | "error"; label: string }> = {
  created: { color: "default", label: "已创建" },
  queued: { color: "info", label: "排队中" },
  parsing: { color: "info", label: "解析中" },
  paused: { color: "warning", label: "已暂停" },
  completed: { color: "success", label: "已完成" },
  failed: { color: "error", label: "失败" },
};

interface Props {
  tasks: TaskDTO[];
  onChanged: () => void;
}

export function TaskTable({ tasks, onChanged }: Props) {
  const handleAction = async (
    id: string,
    action: "pause" | "resume" | "retry" | "delete"
  ) => {
    try {
      if (action === "pause") await api.pauseTask(id);
      else if (action === "resume") await api.resumeTask(id);
      else if (action === "retry") await api.retryTask(id);
      else if (action === "delete") {
        if (!confirm("确认删除任务及其结果?")) return;
        await api.deleteTask(id);
      }
      onChanged();
    } catch (e) {
      alert(e instanceof Error ? e.message : "操作失败");
    }
  };

  if (tasks.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-12 text-center text-muted-foreground">
        暂无任务,上传一个 PDF 试试
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead className="bg-muted text-xs uppercase text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-left">文件名</th>
            <th className="px-3 py-2 text-left">大小</th>
            <th className="px-3 py-2 text-left">状态</th>
            <th className="px-3 py-2 text-left w-64">进度</th>
            <th className="px-3 py-2 text-left">创建时间</th>
            <th className="px-3 py-2 text-right">操作</th>
          </tr>
        </thead>
        <tbody>
          {tasks.map((t) => {
            const badge = STATUS_BADGE[t.status];
            const pct = t.total_pages > 0 ? (t.done_pages / t.total_pages) * 100 : 0;
            return (
              <tr key={t.id} className="border-t border-border">
                <td className="px-3 py-2 font-medium">
                  <Link to={`/tasks/${t.id}`} className="hover:underline">
                    {t.file_name || t.id}
                  </Link>
                </td>
                <td className="px-3 py-2 text-muted-foreground">
                  {t.file_size ? formatBytes(t.file_size) : "-"}
                </td>
                <td className="px-3 py-2">
                  <Badge color={badge.color}>{badge.label}</Badge>
                </td>
                <td className="px-3 py-2">
                  <div className="flex items-center gap-2">
                    <Progress value={pct} />
                    <span className="text-xs tabular-nums text-muted-foreground">
                      {t.done_pages}/{t.total_pages || "?"}
                    </span>
                  </div>
                </td>
                <td className="px-3 py-2 text-muted-foreground">
                  {formatTime(t.created_at)}
                </td>
                <td className="px-3 py-2">
                  <div className="flex justify-end gap-1">
                    {t.status === "parsing" && (
                      <Button size="sm" variant="outline" onClick={() => handleAction(t.id, "pause")}>
                        暂停
                      </Button>
                    )}
                    {(t.status === "paused" || t.status === "queued") && (
                      <Button size="sm" variant="outline" onClick={() => handleAction(t.id, "resume")}>
                        继续
                      </Button>
                    )}
                    {t.status === "failed" && (
                      <Button size="sm" variant="outline" onClick={() => handleAction(t.id, "retry")}>
                        重试
                      </Button>
                    )}
                    {t.status === "completed" && (
                      <Link to={`/tasks/${t.id}/preview`}>
                        <Button size="sm">预览</Button>
                      </Link>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handleAction(t.id, "delete")}
                    >
                      删除
                    </Button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
