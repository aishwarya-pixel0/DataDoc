import axios from "axios";
import type { DatasetPreviewResponse, DemoDatasetInfo, SessionInfo } from "@/types";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as any;
    if (data?.error?.message) return data.error.message;
    if (data?.detail) {
      return typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    }
    return err.message || "Request failed";
  }
  return err instanceof Error ? err.message : "An unexpected error occurred";
}

export const datasetApi = {
  listDemos: async (): Promise<DemoDatasetInfo[]> => {
    const { data } = await api.get("/datasets/demos");
    return data;
  },
  loadDemo: async (demoId: string): Promise<DatasetPreviewResponse> => {
    const { data } = await api.post(`/datasets/demo/${demoId}`);
    return data;
  },
  listExcelSheets: async (file: File): Promise<{ filename: string; sheets: string[] }> => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await api.post("/datasets/excel-sheets", form);
    return data;
  },
  upload: async (
    file: File,
    opts?: {
      sheetName?: string;
      delimiter?: string;
      replaceSessionId?: string;
      onProgress?: (pct: number) => void;
    }
  ): Promise<DatasetPreviewResponse> => {
    const form = new FormData();
    form.append("file", file);
    if (opts?.sheetName) form.append("sheet_name", opts.sheetName);
    if (opts?.delimiter) form.append("delimiter", opts.delimiter);
    if (opts?.replaceSessionId) form.append("replace_session_id", opts.replaceSessionId);
    const { data } = await api.post("/datasets/upload", form, {
      onUploadProgress: (evt) => {
        if (evt.total && opts?.onProgress) {
          opts.onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },
  getInfo: async (sessionId: string): Promise<SessionInfo> => {
    const { data } = await api.get(`/datasets/${sessionId}/info`);
    return data;
  },
  getPreview: async (sessionId: string, page = 1, pageSize = 20): Promise<DatasetPreviewResponse> => {
    const { data } = await api.get(`/datasets/${sessionId}/preview`, {
      params: { page, page_size: pageSize },
    });
    return data;
  },
  compare: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/datasets/${sessionId}/compare`);
    return data;
  },
  deleteSession: async (sessionId: string): Promise<void> => {
    await api.delete(`/datasets/${sessionId}`);
  },
};

export const profilingApi = {
  getProfile: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/profiling/${sessionId}`);
    return data;
  },
  getFeatures: async (
    sessionId: string,
    params?: {
      correlation_threshold?: number;
      multicollinearity_threshold?: number;
      target_column?: string;
    }
  ): Promise<any> => {
    const { data } = await api.get(`/profiling/${sessionId}/features`, { params });
    return data;
  },
};

export const qualityApi = {
  getAssessment: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/quality/${sessionId}`);
    return data;
  },
  evaluateWithWeights: async (sessionId: string, weights: Record<string, number>): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/evaluate`, { weights });
    return data;
  },
  saveRules: async (sessionId: string, rules: any[]): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/rules`, { rules });
    return data;
  },
  getMissing: async (sessionId: string, hasTemporalOrder = false): Promise<any> => {
    const { data } = await api.get(`/quality/${sessionId}/missing`, {
      params: { has_temporal_order: hasTemporalOrder },
    });
    return data;
  },
  applyMissing: async (sessionId: string, payload: any): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/missing/apply`, payload);
    return data;
  },
  getDuplicates: async (sessionId: string, subsetColumns?: string[]): Promise<any> => {
    const { data } = await api.get(`/quality/${sessionId}/duplicates`, {
      params: subsetColumns?.length ? { subset_columns: subsetColumns.join(",") } : undefined,
    });
    return data;
  },
  applyDuplicates: async (sessionId: string, payload: any): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/duplicates/apply`, payload);
    return data;
  },
  detectOutliers: async (sessionId: string, payload: any): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/outliers/detect`, payload);
    return data;
  },
  applyOutliers: async (sessionId: string, payload: any): Promise<any> => {
    const { data } = await api.post(`/quality/${sessionId}/outliers/apply`, payload);
    return data;
  },
};

export const preprocessingApi = {
  listOperations: async (): Promise<any> => {
    const { data } = await api.get("/preprocessing/operations");
    return data;
  },
  preview: async (sessionId: string, payload: { operation: string; columns: string[]; params?: any }): Promise<any> => {
    const { data } = await api.post(`/preprocessing/${sessionId}/preview`, payload);
    return data;
  },
  apply: async (sessionId: string, payload: { operation: string; columns: string[]; params?: any }): Promise<any> => {
    const { data } = await api.post(`/preprocessing/${sessionId}/apply`, payload);
    return data;
  },
  getHistory: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/preprocessing/${sessionId}/history`);
    return data;
  },
  undo: async (sessionId: string): Promise<any> => {
    const { data } = await api.post(`/preprocessing/${sessionId}/undo`);
    return data;
  },
  redo: async (sessionId: string): Promise<any> => {
    const { data } = await api.post(`/preprocessing/${sessionId}/redo`);
    return data;
  },
  restoreOriginal: async (sessionId: string): Promise<any> => {
    const { data } = await api.post(`/preprocessing/${sessionId}/restore-original`);
    return data;
  },
  getCode: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/preprocessing/${sessionId}/code`);
    return data;
  },
};

export const recommendationsApi = {
  getAll: async (sessionId: string, params?: any): Promise<any> => {
    const { data } = await api.get(`/recommendations/${sessionId}`, { params });
    return data;
  },
  dismiss: async (sessionId: string, recommendationId: string): Promise<any> => {
    const { data } = await api.post(`/recommendations/${sessionId}/dismiss`, {
      recommendation_id: recommendationId,
    });
    return data;
  },
  revisit: async (sessionId: string, recommendationId: string): Promise<any> => {
    const { data } = await api.post(`/recommendations/${sessionId}/revisit`, {
      recommendation_id: recommendationId,
    });
    return data;
  },
  apply: async (sessionId: string, recommendationId: string, targetColumn?: string): Promise<any> => {
    const { data } = await api.post(`/recommendations/${sessionId}/apply`, {
      recommendation_id: recommendationId,
      target_column: targetColumn,
    });
    return data;
  },
};

export const mlApi = {
  listModels: async (): Promise<any> => {
    const { data } = await api.get("/ml/models");
    return data;
  },
  analyzeImbalance: async (sessionId: string, targetColumn: string): Promise<any> => {
    const { data } = await api.post(`/ml/${sessionId}/class-imbalance`, {
      target_column: targetColumn,
    });
    return data;
  },
  train: async (sessionId: string, payload: any): Promise<any> => {
    const { data } = await api.post(`/ml/${sessionId}/train`, payload);
    return data;
  },
  listExperiments: async (sessionId: string): Promise<any> => {
    const { data } = await api.get(`/ml/${sessionId}/experiments`);
    return data;
  },
};

export const reportsApi = {
  exportUrl: (sessionId: string, kind: string): string =>
    `${API_BASE_URL}/reports/${sessionId}/export/${kind}`,
};
