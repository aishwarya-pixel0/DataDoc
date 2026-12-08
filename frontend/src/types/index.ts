export interface SessionInfo {
  session_id: string;
  filename: string;
  file_type: string;
  sheet_name?: string | null;
  delimiter?: string | null;
  encoding?: string | null;
  rows: number;
  columns: number;
  original_rows: number;
  original_columns: number;
  current_version: number;
  history_length: number;
  can_undo: boolean;
  can_redo: boolean;
  created_at: string;
  last_accessed: string;
  expires_at: string;
}

export interface DatasetPreviewResponse {
  session: SessionInfo;
  columns: string[];
  dtypes: Record<string, string>;
  records: Record<string, any>[];
  page: number;
  page_size: number;
  total_rows: number;
  total_pages: number;
}

export interface DemoDatasetInfo {
  id: string;
  name: string;
  filename: string;
  description: string;
  rows: number;
  columns: number;
  target_column: string;
  problem_type: string;
  highlighted_issues: string[];
}

export interface ToastMessage {
  id: string;
  title: string;
  description?: string;
  variant: "info" | "success" | "warning" | "error";
}

export interface HistoryEntry {
  operation_id: string;
  version: number;
  previous_version: number;
  operation_type: string;
  description: string;
  affected_columns: string[];
  parameters: Record<string, any>;
  timestamp: string;
  affected_records: number;
  python_code: string;
  row_count_before: number;
  row_count_after: number;
  col_count_before: number;
  col_count_after: number;
}
