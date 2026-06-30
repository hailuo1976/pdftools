// 与后端 schemas.py 对齐的类型定义。

export type TaskStatus =
  | "created"
  | "queued"
  | "parsing"
  | "paused"
  | "completed"
  | "failed";

export type TaskStage = "upload" | "parse" | "ocr" | "llm" | "export" | "done";

export type BlockType = "heading" | "paragraph" | "list" | "table" | "image";

export interface BBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface BlockBase {
  type: BlockType;
  page_no: number;
  bbox?: BBox | null;
  extra?: Record<string, unknown>;
}

export interface HeadingBlock extends BlockBase {
  type: "heading";
  level: number;
  text: string;
}

export interface ParagraphBlock extends BlockBase {
  type: "paragraph";
  text: string;
}

export interface ListBlock extends BlockBase {
  type: "list";
  ordered?: boolean;
  items: string[];
}

export interface TableBlock extends BlockBase {
  type: "table";
  rows: number;
  cols: number;
  cells: (string | null)[][];
  markdown: string;
}

export interface ImageBlock extends BlockBase {
  type: "image";
  caption?: string | null;
  image_ref?: string | null;
}

export type Block =
  | HeadingBlock
  | ParagraphBlock
  | ListBlock
  | TableBlock
  | ImageBlock;

export interface HeadingTOC {
  level: number;
  text: string;
  page_no: number;
  children: HeadingTOC[];
}

export interface DocumentMetadata {
  title?: string | null;
  author?: string | null;
  pages: number;
  language?: string | null;
  source?: string | null;
}

export interface PageDTO {
  page_no: number;
  blocks: Block[];
}

export interface LLMAnalysis {
  summary?: string | null;
  keywords?: string[];
  entities?: Record<string, unknown>;
  fields?: Record<string, unknown>;
  qa?: Record<string, unknown>[];
}

export interface DocumentDTO {
  metadata: DocumentMetadata;
  toc: HeadingTOC[];
  pages: PageDTO[];
  analysis: LLMAnalysis;
}

export interface TaskErrorDTO {
  type: string;
  message: string;
  page_no?: number | null;
  stage?: string | null;
  stack?: string | null;
}

export interface TaskDTO {
  id: string;
  file_id: string;
  user_id: string;
  status: TaskStatus;
  current_stage: TaskStage;
  total_pages: number;
  done_pages: number;
  error: TaskErrorDTO | null;
  retry_count: number;
  max_retries: number;
  created_at: string;
  updated_at: string;
  file_name?: string | null;
  file_size?: number | null;
}

export interface TaskListDTO {
  items: TaskDTO[];
  total: number;
}
