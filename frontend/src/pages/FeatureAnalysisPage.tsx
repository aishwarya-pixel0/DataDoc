import React, { useEffect, useState } from "react";
import { AlertTriangle, GitBranch } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, profilingApi } from "@/services/api";

export function FeatureAnalysisPage() {
  const { session } = useApp();
  const [data, setData] = useState<any>(null);
  const [allCols, setAllCols] = useState<string[]>([]);
  const [corrMethod, setCorrMethod] = useState<"pearson" | "spearman">("pearson");
  const [corrThresh, setCorrThresh] = useState(0.75);
  const [multiThresh, setMultiThresh] = useState(0.85);
  const [targetCol, setTargetCol] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadFeatures = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const [feat, prof] = await Promise.all([
        profilingApi.getFeatures(session.session_id, {
          correlation_threshold: corrThresh,
          multicollinearity_threshold: multiThresh,
          target_column: targetCol || undefined,
        }),
        profilingApi.getProfile(session.session_id),
      ]);
      setData(feat);
      setAllCols(prof.columns.map((c: any) => c.column));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFeatures();
  }, [session?.session_id, session?.current_version, targetCol]);

  if (!session) return <EmptyState />;
  if (loading && !data) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={loadFeatures} />;
  if (!data) return null;

  const { correlation, characteristics, target_analysis } = data;
  const matrix = corrMethod === "pearson" ? correlation.pearson_matrix : correlation.spearman_matrix;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          Feature & Correlation Analysis
          <InfoTooltip
            title="Correlation & Leakage"
            text="Understand Pearson vs Spearman correlation, multicollinearity, and target leakage risks."
            topicId="correlation"
          />
        </h1>
        <p className="text-sm text-muted-foreground">
          Inspect linear/rank correlations, multicollinearity warnings, structural feature flags, and target relationships.
        </p>
      </div>

      {/* Controls */}
      <Card>
        <CardContent className="pt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5 items-end">
          <div>
            <label className="text-xs font-medium">Correlation Method</label>
            <Select value={corrMethod} onChange={(e) => setCorrMethod(e.target.value as any)} className="mt-1">
              <option value="pearson">Pearson (Linear)</option>
              <option value="spearman">Spearman (Monotonic Rank)</option>
            </Select>
          </div>
          <div>
            <label className="text-xs font-medium">Strong Correlation Threshold</label>
            <Input type="number" step="0.05" min="0.3" max="0.99" value={corrThresh} onChange={(e) => setCorrThresh(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Multicollinearity Threshold</label>
            <Input type="number" step="0.05" min="0.5" max="0.99" value={multiThresh} onChange={(e) => setMultiThresh(Number(e.target.value))} className="mt-1" />
          </div>
          <div>
            <label className="text-xs font-medium">Target Variable (optional)</label>
            <Select value={targetCol} onChange={(e) => setTargetCol(e.target.value)} className="mt-1">
              <option value="">None</option>
              {allCols.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </Select>
          </div>
          <div>
            <Button onClick={loadFeatures} className="w-full">Update Analysis</Button>
          </div>
        </CardContent>
      </Card>

      {/* Target Leakage Warnings */}
      {characteristics.target_leakage_warnings?.length > 0 && (
        <div className="space-y-2">
          {characteristics.target_leakage_warnings.map((w: any) => (
            <div key={w.feature} className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs">
              <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Potential Target Leakage Warning: {w.feature}</p>
                <p className="mt-1 text-muted-foreground">{w.warning}</p>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Heatmap */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-primary" />
            {corrMethod === "pearson" ? "Pearson" : "Spearman"} Correlation Heatmap
          </CardTitle>
        </CardHeader>
        <CardContent>
          {correlation.columns.length >= 2 ? (
            <PlotlyChart
              height={420}
              data={[
                {
                  type: "heatmap",
                  z: matrix,
                  x: correlation.columns,
                  y: correlation.columns,
                  zmin: -1,
                  zmax: 1,
                  colorscale: "RdBu",
                  reversescale: true,
                },
              ]}
              layout={{ margin: { t: 20, b: 100, l: 120, r: 20 } }}
            />
          ) : (
            <div className="p-8 text-center text-xs text-muted-foreground">
              At least 2 non-constant numerical columns are required to compute a correlation matrix.
            </div>
          )}
        </CardContent>
      </Card>

      {/* Multicollinearity & Strong Pairs */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Multicollinearity Warnings ({correlation.multicollinearity_warnings.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {correlation.multicollinearity_warnings.length === 0 ? (
              <p className="text-muted-foreground">No feature pairs exceed |r| ≥ {multiThresh}.</p>
            ) : (
              correlation.multicollinearity_warnings.map((w: any, i: number) => (
                <div key={i} className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3">
                  <div className="flex items-center gap-2">
                    <Badge variant="warning">{w.severity.toUpperCase()}</Badge>
                    <span className="font-semibold">{w.feature_a} ↔ {w.feature_b}</span>
                    <span className="font-mono">r = {w.pearson}</span>
                  </div>
                  <p className="mt-1 text-muted-foreground">{w.message}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Strong Positive & Negative Pairs (|r| ≥ {corrThresh})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {[...correlation.strong_positive, ...correlation.strong_negative].length === 0 ? (
              <p className="text-muted-foreground">No pairs exceed the selected correlation threshold.</p>
            ) : (
              [...correlation.strong_positive, ...correlation.strong_negative].map((p: any, i: number) => (
                <div key={i} className="flex items-center justify-between rounded-lg border border-border p-2.5">
                  <span className="font-medium">{p.feature_a} &amp; {p.feature_b}</span>
                  <div className="font-mono space-x-2">
                    <Badge variant={p.pearson >= 0 ? "default" : "danger"}>Pearson: {p.pearson}</Badge>
                    <Badge variant="outline">Spearman: {p.spearman}</Badge>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Target Relationships */}
      {target_analysis?.target_column && (
        <Card>
          <CardHeader>
            <CardTitle>Feature Relationships with Target: {target_analysis.target_column}</CardTitle>
            <CardDescription>Target type inferred: {target_analysis.target_kind}</CardDescription>
          </CardHeader>
          <CardContent>
            <PlotlyChart
              height={320}
              data={[
                {
                  type: "bar",
                  x: target_analysis.relationships.map((r: any) => r.feature),
                  y: target_analysis.relationships.map((r: any) => r.abs_value),
                  text: target_analysis.relationships.map((r: any) => `${r.metric}: ${r.value}`),
                  textposition: "auto",
                  marker: { color: "#2563eb" },
                },
              ]}
              layout={{ yaxis: { title: "Association Magnitude", range: [0, 1.05] } }}
            />
          </CardContent>
        </Card>
      )}

      {/* Feature Characteristics Grid */}
      <Card>
        <CardHeader><CardTitle>Structural Feature Characteristics</CardTitle></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">Constant Features ({characteristics.constant_features.length})</div>
            <p className="text-muted-foreground">{characteristics.constant_features.join(", ") || "None"}</p>
          </div>
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">Near-Constant Features ({characteristics.near_constant_features.length})</div>
            <p className="text-muted-foreground">
              {characteristics.near_constant_features.map((f: any) => `${f.column} (${f.dominant_pct}%)`).join(", ") || "None"}
            </p>
          </div>
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">High-Cardinality Categorical ({characteristics.high_cardinality_features.length})</div>
            <p className="text-muted-foreground">
              {characteristics.high_cardinality_features.map((f: any) => `${f.column} (${f.unique_count})`).join(", ") || "None"}
            </p>
          </div>
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">Potential Identifier Columns ({characteristics.potential_identifier_columns.length})</div>
            <p className="text-muted-foreground">{characteristics.potential_identifier_columns.join(", ") || "None"}</p>
          </div>
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">Highly Skewed Numerical ({characteristics.highly_skewed_features.length})</div>
            <p className="text-muted-foreground">
              {characteristics.highly_skewed_features.map((f: any) => `${f.column} (${f.skewness})`).join(", ") || "None"}
            </p>
          </div>
          <div className="rounded-lg border border-border p-3 space-y-1">
            <div className="font-semibold">Mixed Data Types ({characteristics.mixed_type_features.length})</div>
            <p className="text-muted-foreground">
              {characteristics.mixed_type_features.map((f: any) => `${f.column} (${f.invalid_numeric_count} invalid)`).join(", ") || "None"}
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
