import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { TaskDTO } from "@/types/document";
import { UploadDropzone } from "@/components/UploadDropzone";
import { TaskTable } from "@/components/TaskTable";

export function FileListPage() {
  const [tasks, setTasks] = useState<TaskDTO[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.listTasks();
      setTasks(data.items);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    // 轮询:任务状态变化(MVP 简化,不依赖 WS)
    const timer = setInterval(() => void refresh(), 3000);
    return () => clearInterval(timer);
  }, [refresh]);

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-6">
      <div>
        <h2 className="mb-1 text-xl font-semibold">文件列表</h2>
        <p className="text-sm text-muted-foreground">
          上传 PDF 文件后,系统自动开始流式解析。
        </p>
      </div>
      <UploadDropzone onUploaded={() => void refresh()} />
      {loading && tasks.length === 0 ? (
        <div className="p-12 text-center text-muted-foreground">加载中...</div>
      ) : (
        <TaskTable tasks={tasks} onChanged={() => void refresh()} />
      )}
    </div>
  );
}
