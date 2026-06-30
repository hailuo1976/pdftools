import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/lib/api";
import type { TaskDTO } from "@/types/document";
import { useTaskProgress } from "@/lib/ws";
import { Badge, Button, Card, Progress } from "@/components/ui";

const STAGES = ["upload", "parse", "ocr", "llm", "export", "done"] as const;

export function ProgressPage() {
  const { id } = useParams<{ id: string }>();
  const [task, setTask] = useState<TaskDTO | null>(null);
  const { snapshot, latest, connState } = useTaskProgress(id);

  useEffect(() => {
    if (!id) return;
    void api.getTask(id).then(setTask);
  }, [id]);

  // 用 WS 推送的数据更新本地状态
  useEffect(() => {
    if (!task || !latest) return;
    setTask({
      ...task,
      done_pages: latest.done_pages ?? task.done_pages,
      total_pages: latest.total_pages ?? task.total_pages,
      status: (latest.status as TaskDTO["status"]) || task.status,
    });
  }, [latest]);

  if (!task) {
    return <div className="p-12 text-center text-muted-foreground">加载中...</div>;
  }

  const pct = task.total_pages > 0 ? (task.done_pages / task.total_pages) * 100 : 0;
  const stageIndex = STAGES.indexOf(task.current_stage);

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold">{task.file_name}</h2>
          <div className="text-xs text-muted-foreground">task: {task.id}</div>
        </div>
        <div className="flex gap-2">
          <Link to="/">
            <Button variant="ghost" size="sm">返回列表</Button>
          </Link>
          {task.status === "completed" && (
            <Link to={`/tasks/${task.id}/preview`}>
              <Button size="sm">查看预览</Button>
            </Link>
          )}
        </div>
      </div>

      <Card className="p-6">
        <div className="mb-2 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Badge
              color={
                task.status === "completed"
                  ? "success"
                  : task.status === "failed"
                  ? "error"
                  : task.status === "paused"
                  ? "warning"
                  : "info"
              }
            >
              {task.status}
            </Badge>
            <span className="text-xs text-muted-foreground">
              WS: {connState}
            </span>
          </div>
          <span className="text-sm tabular-nums">
            {task.done_pages} / {task.total_pages || "?"} 页 · {pct.toFixed(1)}%
          </span>
        </div>
        <Progress value={pct} className="h-3" />
      </Card>

      <Card className="p-4">
        <div className="mb-2 text-xs font-medium uppercase text-muted-foreground">阶段</div>
        <ol className="flex items-center gap-2 text-xs">
          {STAGES.map((s, i) => {
            const state =
              i < stageIndex ? "done" : i === stageIndex ? "active" : "pending";
            return (
              <li key={s} className="flex items-center gap-2">
                <span
                  className={`rounded-full px-2 py-0.5 ${
                    state === "done"
                      ? "bg-emerald-100 text-emerald-800"
                      : state === "active"
                      ? "bg-blue-100 text-blue-800"
                      : "bg-muted text-muted-foreground"
                  }`}
                >
                  {s}
                </span>
                {i < STAGES.length - 1 && <span>→</span>}
              </li>
            );
          })}
        </ol>
      </Card>

      {task.error && (
        <Card className="border-destructive/40 bg-red-50 p-4">
          <div className="mb-1 text-sm font-medium text-destructive">错误报告</div>
          <pre className="whitespace-pre-wrap text-xs">
            {JSON.stringify(task.error, null, 2)}
          </pre>
          {task.retry_count < task.max_retries && (
            <Button
              className="mt-3"
              size="sm"
              variant="outline"
              onClick={async () => {
                await api.retryTask(task.id);
                const fresh = await api.getTask(task.id);
                setTask(fresh);
              }}
            >
              重试(剩余 {task.max_retries - task.retry_count})
            </Button>
          )}
        </Card>
      )}

      {snapshot && (
        <Card className="p-4">
          <div className="mb-1 text-xs text-muted-foreground">WS 快照</div>
          <pre className="text-xs">
            {JSON.stringify(snapshot, null, 2)}
          </pre>
        </Card>
      )}
    </div>
  );
}
