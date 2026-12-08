import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Database,
  FileSpreadsheet,
  RefreshCw,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { DataTable } from "@/components/common/DataTable";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Select } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { datasetApi, extractErrorMessage } from "@/services/api";
import type { DatasetPreviewResponse, DemoDatasetInfo } from "@/types";

export function UploadPage() {
  const { session, setSession, clearSession, addToast } = useApp();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [excelSheets, setExcelSheets] = useState<string[]>([]);
  const [selectedSheet, setSelectedSheet] = useState<string>("");
  const [delimiter, setDelimiter] = useState<string>("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const [demos, setDemos] = useState<DemoDatasetInfo[]>([]);
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [page, setPage] = useState(1);

  useEffect(() => {
    datasetApi.listDemos().then(setDemos).catch(() => {});
  }, []);

  useEffect(() => {
    if (session?.session_id) {
      datasetApi
        .getPreview(session.session_id, page, 20)
        .then(setPreview)
        .catch(() => {});
    } else {
      setPreview(null);
    }
  }, [session?.session_id, session?.current_version, page]);

  const handleFilePicked = async (file: File) => {
    setError(null);
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".csv") && !lower.endsWith(".xlsx")) {
      setError("Unsupported file format. Please select a .csv or .xlsx file.");
      return;
    }
    setSelectedFile(file);
    setExcelSheets([]);
    setSelectedSheet("");

    if (lower.endsWith(".xlsx")) {
      try {
        const res = await datasetApi.listExcelSheets(file);
        setExcelSheets(res.sheets);
        setSelectedSheet(res.sheets[0] || "");
      } catch (err) {
        setError(extractErrorMessage(err));
      }
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setUploadProgress(0);
    setError(null);
    try {
      const res = await datasetApi.upload(selectedFile, {
        sheetName: selectedSheet || undefined,
        delimiter: delimiter || undefined,
        replaceSessionId: session?.session_id,
        onProgress: setUploadProgress,
      });
      setSession(res.session);
      setPreview(res);
      setPage(1);
      setSelectedFile(null);
      addToast({
        title: "Dataset uploaded successfully",
        description: `${res.session.filename} (${res.session.rows} rows × ${res.session.columns} columns)`,
        variant: "success",
      });
    } catch (err) {
      const msg = extractErrorMessage(err);
      setError(msg);
      addToast({ title: "Upload failed", description: msg, variant: "error" });
    } finally {
      setUploading(false);
    }
  };

  const handleLoadDemo = async (demoId: string) => {
    setError(null);
    setUploading(true);
    try {
      const res = await datasetApi.loadDemo(demoId);
      setSession(res.session);
      setPreview(res);
      setPage(1);
      addToast({
        title: `Loaded ${res.session.filename}`,
        description: "Original dataset snapshot preserved separately from working copy.",
        variant: "success",
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Upload & Manage Dataset</h1>
          <p className="text-sm text-muted-foreground">
            Upload CSV or Excel (.xlsx) files with automatic delimiter, encoding, and sheet handling.
          </p>
        </div>
        {session && (
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => navigate("/app/profiling")}>
              Proceed to Profiling
            </Button>
            <Button variant="destructive" size="sm" onClick={clearSession}>
              <Trash2 className="h-3.5 w-3.5" />
              Delete Session
            </Button>
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Dropzone */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Upload Local Dataset</CardTitle>
            <CardDescription>
              Files are stored in an isolated temporary session and never executed as code.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                const f = e.dataTransfer.files?.[0];
                if (f) handleFilePicked(f);
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
                dragActive
                  ? "border-primary bg-primary/5"
                  : "border-border hover:border-primary/50 hover:bg-muted/30"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFilePicked(f);
                }}
              />
              <UploadCloud className="mx-auto h-10 w-10 text-primary" />
              <p className="mt-3 text-sm font-semibold">
                {selectedFile ? selectedFile.name : "Drag & drop your CSV or XLSX file here, or click to browse"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {selectedFile
                  ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB selected`
                  : "Max configurable size: 25 MB • Supports UTF-8, Latin-1, comma/semicolon/tab delimiters"}
              </p>
            </div>

            {selectedFile && (
              <div className="grid gap-3 rounded-lg border border-border bg-muted/30 p-4 sm:grid-cols-2">
                {selectedFile.name.toLowerCase().endsWith(".csv") && (
                  <div>
                    <label className="text-xs font-medium">CSV Delimiter (optional override)</label>
                    <Select
                      value={delimiter}
                      onChange={(e) => setDelimiter(e.target.value)}
                      className="mt-1"
                    >
                      <option value="">Auto-detect</option>
                      <option value=",">Comma (,)</option>
                      <option value=";">Semicolon (;)</option>
                      <option value="\t">Tab (\t)</option>
                      <option value="|">Pipe (|)</option>
                    </Select>
                  </div>
                )}

                {excelSheets.length > 0 && (
                  <div>
                    <label className="text-xs font-medium">Select Excel Worksheet</label>
                    <Select
                      value={selectedSheet}
                      onChange={(e) => setSelectedSheet(e.target.value)}
                      className="mt-1"
                    >
                      {excelSheets.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </Select>
                  </div>
                )}

                <div className="flex items-end gap-2 sm:col-span-2">
                  <Button onClick={handleUpload} disabled={uploading}>
                    <CheckCircle2 className="h-4 w-4" />
                    {uploading
                      ? `Uploading (${uploadProgress}%)...`
                      : session
                      ? "Replace Active Dataset"
                      : "Upload & Create Session"}
                  </Button>
                  <Button variant="ghost" onClick={() => setSelectedFile(null)}>
                    Cancel
                  </Button>
                </div>

                {uploading && (
                  <div className="sm:col-span-2">
                    <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Bundled Demo Datasets */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-primary" />
              Synthetic Demo Datasets
            </CardTitle>
            <CardDescription>Explore DataDoctor immediately with built-in dirty datasets.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {demos.map((d) => (
              <div key={d.id} className="rounded-lg border border-border p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold">{d.name}</span>
                  <Badge variant="outline" className="text-[10px] shrink-0">
                    {d.rows}×{d.columns}
                  </Badge>
                </div>
                <p className="text-[11px] text-muted-foreground">{d.description}</p>
                <Button
                  size="sm"
                  variant="secondary"
                  className="w-full"
                  disabled={uploading}
                  onClick={() => handleLoadDemo(d.id)}
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  Load {d.filename}
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Dataset Preview (First 20 records + pagination) */}
      {preview && (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Dataset Preview — {preview.session.filename}</CardTitle>
                <CardDescription className="mt-1">
                  Showing page {preview.page} of {preview.total_pages} ({preview.total_rows.toLocaleString()} total rows,{" "}
                  {preview.columns.length} columns
                  {preview.session.delimiter ? `, delimiter: '${preview.session.delimiter}'` : ""}
                  {preview.session.encoding ? `, encoding: ${preview.session.encoding}` : ""}
                  {preview.session.sheet_name ? `, sheet: ${preview.session.sheet_name}` : ""})
                </CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <span className="text-xs font-mono">
                  {page} / {preview.total_pages}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page >= preview.total_pages}
                  onClick={() => setPage((p) => Math.min(preview.total_pages, p + 1))}
                >
                  Next
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    datasetApi.getPreview(preview.session.session_id, page, 20).then(setPreview)
                  }
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={preview.columns}
              records={preview.records}
              dtypes={preview.dtypes}
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
