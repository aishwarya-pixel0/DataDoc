import React, { useEffect, useState } from "react";
import { Download, History, Redo2, RotateCcw, Undo2 } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { DataTable } from "@/components/common/DataTable";
import { EmptyState } from "@/components/common/EmptyState";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { datasetApi, extractErrorMessage, preprocessingApi, reportsApi } from "@/services/api";

export function HistoryPage() {
  const { session, setSession, undo, redo, addToast } = useApp();
  const [timeline, setTimeline] = useState<any[]>([]);
  const [codeBundle, setCodeBundle] = useState<any>(null);
  const [comparison, setComparison] = useState<any>(null);

  const loadAll = async () => {
    if (!session) return;
    try {
      const [hist, code, cmp] = await Promise.all([
        preprocessingApi.getHistory(session.session_id),
        preprocessingApi.getCode(session.session_id),
        datasetApi.compare(session.session_id),
      ]);
      setTimeline(hist.timeline || []);
      setCodeBundle(code);
      setComparison(cmp);
    } catch (err) {
      addToast({ title: "Failed to load history", description: extractErrorMessage(err), variant: "error" });
    }
  };

  useEffect(() => {
    loadAll();
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;

  const handleRestoreOriginal = async () => {
    try {
      const res = await preprocessingApi.restoreOriginal(session.session_id);
      setSession(res.session);
      addToast({ title: "Restored original dataset", variant: "success" });
    } catch (err) {
      addToast({ title: "Restore failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Transformation History & Code Generation</h1>
          <p className="text-sm text-muted-foreground">
            Audit every applied operation, undo/redo steps, compare original vs current versions, and export Python code.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={undo} disabled={!session.can_undo}>
            <Undo2 className="h-4 w-4" />
            Undo
          </Button>
          <Button variant="outline" size="sm" onClick={redo} disabled={!session.can_redo}>
            <Redo2 className="h-4 w-4" />
            Redo
          </Button>
          <Button variant="outline" size="sm" onClick={handleRestoreOriginal}>
            <RotateCcw className="h-4 w-4" />
            Restore Original
          </Button>
          <a href={reportsApi.exportUrl(session.session_id, "history")} download>
            <Button variant="secondary" size="sm">
              <Download className="h-4 w-4" />
              Export History JSON
            </Button>
          </a>
        </div>
      </div>

      {/* Dataset Version Comparison */}
      {comparison && (
        <Card>
          <CardHeader>
            <CardTitle>Original vs Current Dataset Comparison</CardTitle>
            <CardDescription>
              Shape: {comparison.original_shape.rows}×{comparison.original_shape.columns} →{" "}
              {comparison.current_shape.rows}×{comparison.current_shape.columns} • Missing:{" "}
              {comparison.missing_before} → {comparison.missing_after} • Duplicates:{" "}
              {comparison.duplicates_before} → {comparison.duplicates_after}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {comparison.column_changes?.length > 0 && (
              <div className="overflow-auto rounded-lg border border-border">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted">
                    <tr>
                      <th className="p-2">Column</th>
                      <th className="p-2">Dtype Before → After</th>
                      <th className="p-2">Missing Before → After</th>
                      <th className="p-2">Unique Before → After</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-mono">
                    {comparison.column_changes.map((c: any) => (
                      <tr key={c.column}>
                        <td className="p-2 font-sans font-medium">{c.column}</td>
                        <td className="p-2">{c.dtype_before} → {c.dtype_after}</td>
                        <td className="p-2">{c.missing_before} → {c.missing_after}</td>
                        <td className="p-2">{c.unique_before} → {c.unique_after}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="mb-1.5 text-xs font-semibold">Original Snapshot (First 10 Rows)</p>
                <DataTable columns={Object.keys(comparison.original_preview[0] || {})} records={comparison.original_preview} maxHeight="220px" />
              </div>
              <div>
                <p className="mb-1.5 text-xs font-semibold">Current Working Dataset (First 10 Rows)</p>
                <DataTable columns={Object.keys(comparison.current_preview[0] || {})} records={comparison.current_preview} maxHeight="220px" />
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Transformation Timeline */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-primary" />
            Transformation Timeline ({timeline.length} steps)
          </CardTitle>
        </CardHeader>
        <CardContent>
          {timeline.length === 0 ? (
            <p className="text-xs text-muted-foreground">No transformations recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {timeline.map((step) => (
                <div key={step.operation_id} className="rounded-lg border border-border p-3 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant="default">v{step.previous_version} → v{step.version}</Badge>
                      <span className="font-semibold">{step.description}</span>
                    </div>
                    <span className="font-mono text-[11px] text-muted-foreground">
                      {step.operation_id} • {step.affected_records} affected
                    </span>
                  </div>
                  <pre className="rounded bg-slate-950 p-2.5 font-mono text-[11px] text-slate-200 overflow-x-auto">
                    {step.python_code}
                  </pre>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Full Reproducible Script */}
      {codeBundle && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Required dependencies:</span>
            {codeBundle.dependencies.map((d: string) => (
              <Badge key={d} variant="outline" className="font-mono">{d}</Badge>
            ))}
          </div>
          <CodeViewer
            code={codeBundle.script}
            filename={codeBundle.filename}
            title="Full Reproducible Preprocessing Script"
          />
        </div>
      )}
    </div>
  );
}
