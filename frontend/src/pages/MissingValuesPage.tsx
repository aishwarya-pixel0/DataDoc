import React, { useEffect, useState } from "react";
import { CheckCircle2, Eye, Sparkles } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { DataTable } from "@/components/common/DataTable";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, qualityApi } from "@/services/api";

export function MissingValuesPage() {
  const { session, setSession, addToast } = useApp();
  const [data, setData] = useState<any>(null);
  const [hasTemporalOrder, setHasTemporalOrder] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [strategy, setStrategy] = useState("median");
  const [selectedCols, setSelectedCols] = useState<string[]>([]);
  const [constantVal, setConstantVal] = useState("");
  const [nNeighbors, setNNeighbors] = useState(5);
  const [previewResult, setPreviewResult] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadMissing = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const res = await qualityApi.getMissing(session.session_id, hasTemporalOrder);
      setData(res);
      setPreviewResult(null);
      const colsWithMissing = res.columns.filter((c: any) => c.missing_count > 0).map((c: any) => c.column);
      if (colsWithMissing.length && selectedCols.length === 0) {
        setSelectedCols([colsWithMissing[0]]);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMissing();
  }, [session?.session_id, session?.current_version, hasTemporalOrder]);

  if (!session) return <EmptyState />;
  if (loading && !data) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={loadMissing} />;
  if (!data) return null;

  const { summary, columns, heatmap, incomplete_records, recommendations } = data;
  const colsWithMissing = columns.filter((c: any) => c.missing_count > 0);

  const toggleCol = (col: string) => {
    setSelectedCols((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    );
  };

  const runTreatment = async (previewOnly: boolean) => {
    setSubmitting(true);
    try {
      const res = await qualityApi.applyMissing(session.session_id, {
        strategy,
        columns: selectedCols,
        constant_value: constantVal || null,
        n_neighbors: nNeighbors,
        preview_only: previewOnly,
      });
      if (previewOnly) {
        setPreviewResult(res);
        addToast({ title: "Preview generated", description: "Review before-and-after impact before applying.", variant: "info" });
      } else {
        setSession(res.session);
        setPreviewResult(null);
        addToast({ title: "Missing value treatment applied", variant: "success" });
      }
    } catch (err) {
      addToast({ title: "Treatment failed", description: extractErrorMessage(err), variant: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            Missing Value Analysis & Imputation
            <InfoTooltip
              title="Missing Data Mechanisms"
              text="Learn MCAR, MAR, and MNAR mechanisms and imputation trade-offs."
              topicId="missing_data"
            />
          </h1>
          <p className="text-sm text-muted-foreground">
            Diagnose missingness patterns, review statistical recommendations, and preview treatments before applying.
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs rounded-lg border border-border bg-card px-3 py-2 cursor-pointer">
          <input
            type="checkbox"
            checked={hasTemporalOrder}
            onChange={(e) => setHasTemporalOrder(e.target.checked)}
          />
          Dataset has meaningful temporal/row order
        </label>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Missing Cells" value={summary.total_missing_cells} subtitle={`${summary.missing_cells_pct}% of all cells`} accent={summary.total_missing_cells > 0 ? "warning" : "success"} />
        <StatCard label="Rows With Missing" value={summary.rows_with_missing} subtitle={`${summary.rows_with_missing_pct}% of rows`} />
        <StatCard label="Columns Affected" value={summary.columns_with_missing} subtitle={`Out of ${summary.total_columns} columns`} />
        <StatCard label="Recommendations" value={recommendations.length} subtitle="Evidence-based per column" />
      </div>

      {/* Distribution & Heatmap */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Column-wise Missing Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            {colsWithMissing.length > 0 ? (
              <PlotlyChart
                height={280}
                data={[
                  {
                    type: "bar",
                    x: colsWithMissing.map((c: any) => c.column),
                    y: colsWithMissing.map((c: any) => c.missing_pct),
                    text: colsWithMissing.map((c: any) => `${c.missing_count}`),
                    textposition: "auto",
                    marker: { color: "#f59e0b" },
                  },
                ]}
                layout={{ yaxis: { title: "Missing (%)" } }}
              />
            ) : (
              <div className="p-8 text-center text-xs text-muted-foreground">No missing values remaining!</div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Missingness Heatmap (Sampled Rows)</CardTitle>
            <CardDescription>Yellow = Missing (1), Dark = Present (0)</CardDescription>
          </CardHeader>
          <CardContent>
            <PlotlyChart
              height={280}
              data={[
                {
                  type: "heatmap",
                  z: heatmap.matrix,
                  x: heatmap.columns,
                  y: heatmap.row_labels,
                  colorscale: [
                    [0, "#1e293b"],
                    [1, "#f59e0b"],
                  ],
                  showscale: false,
                },
              ]}
              layout={{ margin: { t: 20, b: 80, l: 70, r: 20 } }}
            />
          </CardContent>
        </Card>
      </div>

      {/* Rule-Based Missing Value Recommendations */}
      {recommendations.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              Rule-Based Missing Value Recommendations
            </CardTitle>
            <CardDescription>
              Recommendations require explicit user confirmation—they are never auto-applied silently.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {recommendations.map((rec: any) => (
              <div key={rec.column} className="rounded-lg border border-border p-4 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant="default">{rec.column}</Badge>
                    <span className="font-semibold text-sm">{rec.recommended_label}</span>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setSelectedCols([rec.column]);
                      setStrategy(rec.recommended_technique);
                    }}
                  >
                    Load into Treatment Form
                  </Button>
                </div>
                <p><strong>Detected issue:</strong> {rec.detected_issue}</p>
                <p className="text-muted-foreground"><strong>Statistical reasoning:</strong> {rec.statistical_reasoning}</p>
                <p className="text-muted-foreground"><strong>Alternatives:</strong> {rec.alternative_techniques.join(" • ")}</p>
                <p className="text-muted-foreground"><strong>Disadvantages:</strong> {rec.potential_disadvantages}</p>
                <p className="text-amber-600 dark:text-amber-400"><strong>When inappropriate:</strong> {rec.inappropriate_conditions}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Treatment Builder */}
      <Card>
        <CardHeader>
          <CardTitle>Interactive Missing Value Treatment</CardTitle>
          <CardDescription>Select columns and a treatment method, preview the impact, then confirm.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="text-xs font-medium">Treatment Strategy</label>
              <Select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="mt-1">
                <option value="mean">Mean Imputation</option>
                <option value="median">Median Imputation</option>
                <option value="mode">Mode Imputation</option>
                <option value="constant">Constant Value Imputation</option>
                <option value="ffill">Forward Fill (ffill)</option>
                <option value="bfill">Backward Fill (bfill)</option>
                <option value="interpolate">Linear Interpolation</option>
                <option value="knn">KNN Imputation</option>
                <option value="drop_rows">Remove Rows with Missing Values</option>
                <option value="drop_columns">Remove Selected Columns</option>
              </Select>
            </div>
            {strategy === "constant" && (
              <div>
                <label className="text-xs font-medium">Constant Fill Value</label>
                <Input value={constantVal} onChange={(e) => setConstantVal(e.target.value)} placeholder="e.g. Unknown or 0" className="mt-1" />
              </div>
            )}
            {strategy === "knn" && (
              <div>
                <label className="text-xs font-medium">K Neighbors</label>
                <Input type="number" min={1} max={25} value={nNeighbors} onChange={(e) => setNNeighbors(Number(e.target.value))} className="mt-1" />
              </div>
            )}
          </div>

          <div>
            <label className="text-xs font-medium">Select Target Columns</label>
            <div className="mt-2 flex flex-wrap gap-2">
              {columns.map((c: any) => (
                <button
                  key={c.column}
                  type="button"
                  onClick={() => toggleCol(c.column)}
                  className={`rounded-md border px-2.5 py-1 text-xs transition-colors ${
                    selectedCols.includes(c.column)
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-background hover:bg-muted"
                  }`}
                >
                  {c.column} {c.missing_count > 0 ? `(${c.missing_count})` : ""}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={submitting} onClick={() => runTreatment(true)}>
              <Eye className="h-4 w-4" />
              Preview Impact
            </Button>
            <Button disabled={submitting} onClick={() => runTreatment(false)}>
              <CheckCircle2 className="h-4 w-4" />
              Confirm & Apply
            </Button>
          </div>

          {previewResult && (
            <div className="space-y-4 rounded-xl border border-primary/30 bg-muted/20 p-4">
              <h4 className="text-sm font-semibold">Before & After Impact Preview</h4>
              <div className="grid gap-3 sm:grid-cols-3 text-xs">
                <div>Rows: <strong>{previewResult.comparison.rows_before}</strong> → <strong>{previewResult.comparison.rows_after}</strong></div>
                <div>Missing Cells: <strong>{previewResult.comparison.total_missing_before}</strong> → <strong>{previewResult.comparison.total_missing_after}</strong></div>
                <div>Affected Records: <strong>{previewResult.comparison.affected_records}</strong></div>
              </div>
              {previewResult.comparison.column_comparisons?.length > 0 && (
                <div className="overflow-auto rounded border border-border">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-muted">
                      <tr>
                        <th className="p-2">Column</th>
                        <th className="p-2">Missing Before → After</th>
                        <th className="p-2">Mean Before → After</th>
                        <th className="p-2">Std Before → After</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {previewResult.comparison.column_comparisons.map((cc: any) => (
                        <tr key={cc.column}>
                          <td className="p-2 font-medium">{cc.column}</td>
                          <td className="p-2 font-mono">{cc.missing_before} → {cc.missing_after}</td>
                          <td className="p-2 font-mono">
                            {cc.mean_before != null ? `${cc.mean_before.toFixed(2)} → ${cc.mean_after?.toFixed(2)}` : "—"}
                          </td>
                          <td className="p-2 font-mono">
                            {cc.std_before != null ? `${cc.std_before.toFixed(2)} → ${cc.std_after?.toFixed(2)}` : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <CodeViewer code={previewResult.python_code} title="Previewed Python Snippet" />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Records with missing values */}
      {incomplete_records.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Sample Records Containing Missing Values</CardTitle>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={Object.keys(incomplete_records[0]).filter((k) => k !== "__row_index__")}
              records={incomplete_records}
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
