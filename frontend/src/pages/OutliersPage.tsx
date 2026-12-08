import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Eye } from "lucide-react";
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

export function OutliersPage() {
  const { session, setSession, addToast } = useApp();
  const [data, setData] = useState<any>(null);
  const [column, setColumn] = useState("");
  const [scatterX, setScatterX] = useState("");
  const [iqrK, setIqrK] = useState(1.5);
  const [zThresh, setZThresh] = useState(3.0);
  const [contamination, setContamination] = useState(0.05);
  const [nEstimators, setNEstimators] = useState(100);
  const [randomState, setRandomState] = useState(42);

  const [action, setAction] = useState("cap");
  const [treatmentSource, setTreatmentSource] = useState<"iqr" | "zscore" | "iso">("iqr");
  const [transformMethod, setTransformMethod] = useState("log1p");
  const [previewResult, setPreviewResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runDetection = async (colOverride?: string) => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const res = await qualityApi.detectOutliers(session.session_id, {
        column: colOverride || column || undefined,
        iqr_multiplier: iqrK,
        zscore_threshold: zThresh,
        contamination,
        n_estimators: nEstimators,
        random_state: randomState,
        scatter_x_column: scatterX || undefined,
      });
      setData(res);
      if (res.selected_column && !colOverride) setColumn(res.selected_column);
      setPreviewResult(null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runDetection();
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;
  if (loading && !data) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={() => runDetection()} />;
  if (!data) return null;

  if (!data.numeric_columns?.length) {
    return (
      <EmptyState
        title="No Numerical Columns Found"
        description="Outlier detection requires at least one numerical feature."
        actionLabel="Go to Dataset Profiling"
        actionPath="/app/profiling"
      />
    );
  }

  const getActiveIndices = () => {
    if (treatmentSource === "iqr") return data.iqr.outlier_indices;
    if (treatmentSource === "zscore") return data.zscore.outlier_indices;
    return data.isolation_forest.outlier_indices;
  };

  const handleTreat = async (previewOnly: boolean) => {
    try {
      const res = await qualityApi.applyOutliers(session.session_id, {
        column: data.selected_column,
        action,
        row_indices: action === "remove" ? getActiveIndices() : [],
        lower_bound: action === "cap" ? data.iqr.lower_bound : undefined,
        upper_bound: action === "cap" ? data.iqr.upper_bound : undefined,
        transform_method: transformMethod,
        preview_only: previewOnly,
      });
      if (previewOnly) {
        setPreviewResult(res);
      } else {
        setSession(res.session);
        setPreviewResult(null);
        addToast({ title: "Outlier treatment applied", variant: "success" });
      }
    } catch (err) {
      addToast({ title: "Outlier treatment failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  const normalPts = data.charts.scatter.points.filter((p: any) => !p.is_outlier);
  const outPts = data.charts.scatter.points.filter((p: any) => p.is_outlier);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          Outlier Detection & Treatment
          <InfoTooltip
            title="Outlier Detection"
            text="Compare IQR, Z-score, and Isolation Forest methods."
            topicId="outlier_detection"
          />
        </h1>
        <p className="text-sm text-muted-foreground">
          Compare univariate statistical bounds (IQR, Z-score) with multivariate Isolation Forest anomaly detection.
        </p>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-primary/30 bg-primary/5 p-4 text-xs">
        <AlertCircle className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <span>{data.explanation}</span>
      </div>

      {/* Configuration Controls */}
      <Card>
        <CardHeader>
          <CardTitle>Detection Parameters</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 items-end">
          <div>
            <label className="text-xs font-medium">Target Column</label>
            <Select
              value={data.selected_column}
              onChange={(e) => {
                setColumn(e.target.value);
                runDetection(e.target.value);
              }}
              className="mt-1"
            >
              {data.numeric_columns.map((c: string) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium">Scatter X-Axis (optional)</label>
            <Select value={scatterX} onChange={(e) => setScatterX(e.target.value)} className="mt-1">
              <option value="">Row Index</option>
              {data.numeric_columns
                .filter((c: string) => c !== data.selected_column)
                .map((c: string) => (
                  <option key={c} value={c}>{c}</option>
                ))}
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium">IQR Multiplier (k)</label>
            <Input type="number" step="0.1" min="0.5" max="5" value={iqrK} onChange={(e) => setIqrK(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Z-score Threshold</label>
            <Input type="number" step="0.1" min="1" max="6" value={zThresh} onChange={(e) => setZThresh(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Isolation Forest Contamination</label>
            <Input type="number" step="0.01" min="0.01" max="0.4" value={contamination} onChange={(e) => setContamination(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Estimators</label>
            <Input type="number" step="10" min="10" max="500" value={nEstimators} onChange={(e) => setNEstimators(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Random State</label>
            <Input type="number" value={randomState} onChange={(e) => setRandomState(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <Button onClick={() => runDetection()} disabled={loading} className="w-full">
              {loading ? "Detecting..." : "Re-run Detection"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Summary & Method Comparison */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="IQR Outliers"
          value={`${data.iqr.outlier_count} (${data.iqr.outlier_pct}%)`}
          subtitle={`Bounds: [${data.iqr.lower_bound.toFixed(2)}, ${data.iqr.upper_bound.toFixed(2)}]`}
          accent={data.iqr.outlier_count > 0 ? "warning" : "success"}
        />
        <StatCard
          label="Z-Score Outliers"
          value={`${data.zscore.outlier_count} (${data.zscore.outlier_pct}%)`}
          subtitle={
            data.zscore.zero_std_warning
              ? "Zero std dev handled safely"
              : `Mean ${data.zscore.mean.toFixed(2)} ± ${zThresh}×${data.zscore.std.toFixed(2)}`
          }
          accent={data.zscore.outlier_count > 0 ? "warning" : "success"}
        />
        <StatCard
          label="Isolation Forest"
          value={`${data.isolation_forest.outlier_count} (${data.isolation_forest.outlier_pct}%)`}
          subtitle={`Multivariate (${data.isolation_forest.features_used.length} features)`}
        />
        <StatCard
          label="Method Agreement"
          value={data.comparison.all_three_agree_count}
          subtitle={`Flagged by all 3 • Union: ${data.comparison.union_count}`}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Box Plot ({data.selected_column})</CardTitle></CardHeader>
          <CardContent>
            <PlotlyChart
              height={290}
              data={[
                {
                  type: "box",
                  y: data.charts.box_values,
                  name: data.selected_column,
                  boxpoints: "outliers",
                  marker: { color: "#2563eb" },
                },
              ]}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Distribution Histogram</CardTitle></CardHeader>
          <CardContent>
            <PlotlyChart
              height={290}
              data={[
                {
                  type: "bar",
                  x: data.charts.histogram.edges.slice(0, -1).map((e: number, i: number) =>
                    `${e.toFixed(1)}–${data.charts.histogram.edges[i + 1].toFixed(1)}`
                  ),
                  y: data.charts.histogram.counts,
                  marker: { color: "#0ea5e9" },
                },
              ]}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Outlier Scatter Plot</CardTitle></CardHeader>
          <CardContent>
            <PlotlyChart
              height={290}
              data={[
                {
                  type: "scatter",
                  mode: "markers",
                  name: "Inliers",
                  x: normalPts.map((p: any) => p.x),
                  y: normalPts.map((p: any) => p.y),
                  marker: { color: "#64748b", size: 6, opacity: 0.65 },
                },
                {
                  type: "scatter",
                  mode: "markers",
                  name: "Flagged Outliers",
                  x: outPts.map((p: any) => p.x),
                  y: outPts.map((p: any) => p.y),
                  text: outPts.map((p: any) => `Row ${p.row_index}: ${p.methods.join(", ")}`),
                  marker: { color: "#ef4444", size: 9, symbol: "diamond" },
                },
              ]}
              layout={{
                xaxis: { title: data.charts.scatter.x_label },
                yaxis: { title: data.charts.scatter.y_label },
              }}
            />
          </CardContent>
        </Card>
      </div>

      {/* Treatment Controls */}
      <Card>
        <CardHeader>
          <CardTitle>Outlier Treatment Options</CardTitle>
          <CardDescription>Retain observations, cap to IQR bounds, remove flagged rows, or transform skewness.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3 items-end">
            <div>
              <label className="text-xs font-medium">Action</label>
              <Select value={action} onChange={(e) => setAction(e.target.value)} className="mt-1">
                <option value="cap">Cap / Winsorize to IQR Bounds</option>
                <option value="remove">Remove Flagged Outliers</option>
                <option value="transform">Apply Nonlinear Transform (log1p / sqrt)</option>
              </Select>
            </div>
            {action === "remove" && (
              <div>
                <label className="text-xs font-medium">Detection Source</label>
                <Select value={treatmentSource} onChange={(e) => setTreatmentSource(e.target.value as any)} className="mt-1">
                  <option value="iqr">IQR Flagged ({data.iqr.outlier_count})</option>
                  <option value="zscore">Z-score Flagged ({data.zscore.outlier_count})</option>
                  <option value="iso">Isolation Forest ({data.isolation_forest.outlier_count})</option>
                </Select>
              </div>
            )}
            {action === "transform" && (
              <div>
                <label className="text-xs font-medium">Transformation</label>
                <Select value={transformMethod} onChange={(e) => setTransformMethod(e.target.value)} className="mt-1">
                  <option value="log1p">log1p (Natural Log 1+x)</option>
                  <option value="sqrt">sqrt (Square Root)</option>
                </Select>
              </div>
            )}
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => handleTreat(true)}>
                <Eye className="h-4 w-4" />
                Preview
              </Button>
              <Button onClick={() => handleTreat(false)}>
                <CheckCircle2 className="h-4 w-4" />
                Confirm & Apply
              </Button>
            </div>
          </div>

          {previewResult && (
            <div className="space-y-3 rounded-xl border border-primary/30 bg-muted/20 p-4 text-xs">
              <div className="flex flex-wrap gap-6">
                <span>Rows: <strong>{previewResult.impact.rows_before}</strong> → <strong>{previewResult.impact.rows_after}</strong></span>
                <span>Affected: <strong>{previewResult.impact.affected_records}</strong></span>
                {previewResult.impact.mean_before != null && (
                  <span>Mean: <strong>{previewResult.impact.mean_before.toFixed(2)}</strong> → <strong>{previewResult.impact.mean_after?.toFixed(2)}</strong></span>
                )}
              </div>
              <CodeViewer code={previewResult.python_code} title="Outlier Treatment Snippet" />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Flagged Records Table */}
      {data.affected_records?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Flagged Outlier Records ({data.affected_records.length} shown)</CardTitle>
          </CardHeader>
          <CardContent>
            <DataTable
              columns={Object.keys(data.affected_records[0]).filter((k) => k !== "__row_index__")}
              records={data.affected_records}
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
