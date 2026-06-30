// 后端 API 客户端封装。所有调用都通过这里,确保类型安全 + 统一错误处理。

import type { DocumentDTO, TaskDTO, TaskListDTO, TaskStatus } from "@/types/document";

const API_BASE = "/api";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  // ---- 任务 ----
  listTasks: (status?: TaskStatus) =>
    request<TaskListDTO>(`/tasks${status ? `?status=${status}` : ""}`),

  getTask: (id: string) => request<TaskDTO>(`/tasks/${id}`),

  uploadFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<TaskDTO>("/tasks", { method: "POST", body: form });
  },

  pauseTask: (id: string) => request<TaskDTO>(`/tasks/${id}/pause`, { method: "POST" }),
  resumeTask: (id: string) => request<TaskDTO>(`/tasks/${id}/resume`, { method: "POST" }),
  retryTask: (id: string) => request<TaskDTO>(`/tasks/${id}/retry`, { method: "POST" }),
  deleteTask: (id: string) =>
    request<void>(`/tasks/${id}`, { method: "DELETE" }),

  // ---- 结果 ----
  getDocument: (id: string) => request<DocumentDTO>(`/tasks/${id}/document`),

  // ---- 导出 ----
  exportUrl: (id: string, format: "txt" | "markdown" | "json") =>
    `${API_BASE}/tasks/${id}/export?format=${format}`,

  // ---- 原始 PDF ----
  rawFileUrl: (fileId: string) => `${API_BASE}/files/${fileId}/raw`,
};
