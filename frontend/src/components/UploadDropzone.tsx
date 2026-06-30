// 文件上传区:支持拖拽 + 点击选择。

import { useCallback, useRef, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui";

interface Props {
  onUploaded: () => void;
}

export function UploadDropzone({ onUploaded }: Props) {
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return;
      const file = files[0];
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        setError("仅支持 PDF 文件");
        return;
      }
      setError(null);
      setUploading(true);
      try {
        await api.uploadFile(file);
        onUploaded();
      } catch (e) {
        setError(e instanceof Error ? e.message : "上传失败");
      } finally {
        setUploading(false);
      }
    },
    [onUploaded]
  );

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragOver(false);
        void handleFiles(e.dataTransfer.files);
      }}
      className={`flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed p-8 transition-colors ${
        dragOver ? "border-primary bg-accent" : "border-border bg-muted/30"
      }`}
    >
      <div className="text-sm text-muted-foreground">
        拖拽 PDF 到此处,或
      </div>
      <Button
        type="button"
        variant="outline"
        disabled={uploading}
        onClick={() => inputRef.current?.click()}
      >
        {uploading ? "上传中..." : "点击选择文件"}
      </Button>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,application/pdf"
        className="hidden"
        onChange={(e) => void handleFiles(e.target.files)}
      />
      {error && <div className="text-sm text-destructive">{error}</div>}
      <div className="text-xs text-muted-foreground">
        MVP:单文件上传,大小上限 256MB
      </div>
    </div>
  );
}
