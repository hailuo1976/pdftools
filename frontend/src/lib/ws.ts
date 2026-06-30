// WebSocket hook:订阅任务进度事件,触发组件重渲染。

import { useEffect, useRef, useState } from "react";

export type ProgressEvent = {
  type: "snapshot" | "page_done" | "page_error" | "status" | "completed" | "failed" | "ping";
  task_id: string;
  done_pages?: number;
  total_pages?: number;
  page_no?: number;
  stage?: string;
  status?: string;
  message?: string;
  error?: unknown;
};

export type ConnState = "connecting" | "open" | "closed";

export function useTaskProgress(taskId: string | undefined) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [snapshot, setSnapshot] = useState<ProgressEvent | null>(null);
  const [connState, setConnState] = useState<ConnState>("connecting");
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!taskId) return;
    setEvents([]);
    setSnapshot(null);
    setConnState("connecting");

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws/tasks/${taskId}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => setConnState("open");
    ws.onclose = () => setConnState("closed");
    ws.onerror = () => setConnState("closed");
    ws.onmessage = (e) => {
      try {
        const ev = JSON.parse(e.data) as ProgressEvent;
        if (ev.type === "snapshot") {
          setSnapshot(ev);
        } else if (ev.type === "ping") {
          // ignore heartbeat
        } else {
          setEvents((prev) => [...prev, ev]);
        }
      } catch {
        // ignore malformed frame
      }
    };

    return () => {
      ws.close();
    };
  }, [taskId]);

  const latest = events[events.length - 1] ?? snapshot;
  return { events, snapshot, latest, connState };
}
