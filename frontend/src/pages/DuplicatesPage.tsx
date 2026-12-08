import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Eye } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { DataTable } from "@/components/common/DataTable";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, profilingApi, qualityApi } from "@/services/api";

export function DuplicatesPage() {
  const { session, setSession, addToast } = useApp();
  const [data, setData] = useState<any>(null);
  const [allCols, setAllCols] = useState<string[]>([]);
  const [subsetCols, setSubsetCols] = useState<string[]>([]);
  const [action, setAction] = useState("keep_first");
  const [selectedRowIndices, setSelectedRowIndices] = useState<number[]>([]);
  const [previewResult, setPreviewResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDuplicates = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const [dup, prof] = await Promise.all([
        qualityApi.getDuplicates(session.session_id, subsetCols),
        profilingApi.getProfile(session.session_id),
      ]);
      setData(dup);
      setAllCols(prof.columns.map((c: any) => c.column));
      setPreviewResult(null);
      setSelectedRowIndices([]);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDuplicates();
  }, [session?.session_id, session?.current_version, subsetCols.join(",")]);

  if (!session) return <EmptyState />;
  if (loading && !data) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={loadDuplicates} />;
  if (!data) return null;

  const { summary, groups, potential_duplicate_identifiers, note } = data;

  const toggleSubsetCol = (col: string) => {
    setSubsetCols((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    );
  };

  const toggleGroupRows = (indices: number[]) => {
    const allSelected = indices.every((i) => selectedRowIndices.includes(i));
    if (allSelected) {
      setSelectedRowIndices((prev) => prev.filter((i) => !indices.includes(i)));
    } else {
      setSelectedRowIndices((prev) => Array.from(new Set([...prev, ...indices])));
    }
  };

  const runTreatment = async (previewOnly: boolean) => {
    try {
      const res = await qualityApi.applyDuplicates(session.session_id, {
        action,
        subset_columns: subsetCols,
        row_indices: selectedRowIndices,
        preview_only: previewOnly,
      });
      if (previewOnly) {
        setPreviewResult(res);
      } else {
        setSession(res.session);
        setPreviewResult(null);
        addToast({ title: "Duplicate treatment applied", variant: "success" });
      }
    } catch (err) {
      addToast({ title: "Duplicate action failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Duplicate Record Detection & Treatment</h1>
        <p className="text-sm text-muted-foreground">
          Detect exact duplicates, subset-key duplicates, and repeated identifier values.
        </p>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-primary/30 bg-primary/5 p-4 text-xs">
        <AlertCircle className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <span>{note}</span>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Exact Extra Duplicates" value={summary.exact_duplicate_extra_rows} subtitle="Rows beyond first occurrence" accent={summary.exact_duplicate_extra_rows > 0 ? "warning" : "success"} />
        <StatCard label="Active Duplicate Rows" value={summary.active_duplicate_involved_rows} subtitle={`${summary.duplicate_pct}% redundant`} />
        <StatCard label="Duplicate Groups" value={summary.duplicate_groups_count} subtitle={subsetCols.length ? `Key: ${subsetCols.join(", ")}` : "All columns"} />
        <StatCard label="Duplicate ID Columns" value={potential_duplicate_identifiers.length} subtitle="ID-like columns with repeats" />
      </div>

      {/* Subset Column Selector */}
      <Card>
        <CardHeader>
          <CardTitle>Detection Scope & Treatment Controls</CardTitle>
          <CardDescription>
            Leave subset columns unselected for exact full-row duplicates, or select key columns (e.g., Student_ID).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {allCols.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => toggleSubsetCol(c)}
                className={`rounded-md border px-2.5 py-1 text-xs ${
                  subsetCols.includes(c)
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-background hover:bg-muted"
                }`}
              >
                {c}
              </button>
            ))}
          </div>

          <div className="grid gap-3 sm:grid-cols-3 items-end">
            <div>
              <label className="text-xs font-medium">Treatment Action</label>
              <Select value={action} onChange={(e) => setAction(e.target.value)} className="mt-1">
                <option value="keep_first">Keep First Occurrence</option>
                <option value="keep_last">Keep Last Occurrence</option>
                <option value="remove_selected">Remove Selected Row Indices ({selectedRowIndices.length})</option>
                <option value="remove_all_duplicates">Remove All Occurrences of Duplicate Groups</option>
              </Select>
            </div>
            <div className="flex gap-2 sm:col-span-2">
              <Button variant="outline" onClick={() => runTreatment(true)}>
                <Eye className="h-4 w-4" />
                Preview Impact
              </Button>
              <Button onClick={() => runTreatment(false)}>
                <CheckCircle2 className="h-4 w-4" />
                Confirm & Apply
              </Button>
            </div>
          </div>

          {previewResult && (
            <div className="space-y-3 rounded-xl border border-primary/30 bg-muted/20 p-4 text-xs">
              <h4 className="text-sm font-semibold">Impact Preview</h4>
              <div className="flex flex-wrap gap-6">
                <span>Rows Before: <strong>{previewResult.impact.rows_before}</strong></span>
                <span>Rows After: <strong>{previewResult.impact.rows_after}</strong></span>
                <span>Rows Removed: <strong>{previewResult.impact.rows_removed} ({previewResult.impact.removal_pct}%)</strong></span>
              </div>
              <CodeViewer code={previewResult.python_code} title="Duplicate Removal Snippet" />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Potential Duplicate Identifiers */}
      {potential_duplicate_identifiers.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Potential Duplicate Identifiers</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {potential_duplicate_identifiers.map((pid: any) => (
              <div key={pid.column} className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3">
                <strong>{pid.column}</strong> has {pid.duplicate_id_count} repeated ID value(s) (uniqueness {pid.uniqueness_pct}%).
                <div className="mt-1 font-mono text-[11px]">
                  Sample repeats: {JSON.stringify(pid.sample_repeated_ids)}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Duplicate Groups */}
      <Card>
        <CardHeader>
          <CardTitle>Duplicate Record Groups ({groups.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {groups.length === 0 ? (
            <p className="text-xs text-muted-foreground">No duplicate groups found for the selected scope.</p>
          ) : (
            groups.map((grp: any) => {
              const groupCols = Object.keys(grp.records[0]).filter((k) => k !== "__row_index__");
              return (
                <div key={grp.group_id} className="space-y-2 rounded-lg border border-border p-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs">
                      <Badge variant="warning">{grp.count} occurrences</Badge>
                      <span className="font-mono text-muted-foreground">
                        Row indices: {grp.row_indices.join(", ")}
                      </span>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => toggleGroupRows(grp.row_indices.slice(1))}
                    >
                      Select Extra Copies ({grp.row_indices.slice(1).join(", ")})
                    </Button>
                  </div>
                  <DataTable columns={groupCols} records={grp.records} maxHeight="180px" />
                </div>
              );
            })
          )}
        </CardContent>
      </Card>
    </div>
  );
}
