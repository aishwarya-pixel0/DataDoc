import React, { useEffect, useState } from "react";
import { BarChart3, Hash, Layers, Type } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, profilingApi } from "@/services/api";

export function ProfilingPage() {
  const { session } = useApp();
  const [profile, setProfile] = useState<any>(null);
  const [selectedCol, setSelectedCol] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProfile = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const data = await profilingApi.getProfile(session.session_id);
      setProfile(data);
      if (data.columns?.length && !data.columns.some((c: any) => c.column === selectedCol)) {
        setSelectedCol(data.columns[0].column);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile();
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;
  if (loading && !profile) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={loadProfile} />;
  if (!profile) return null;

  const { summary, columns, missing_distribution } = profile;
  const activeCol = columns.find((c: any) => c.column === selectedCol) || columns[0];

  const missingCols = missing_distribution.filter((m: any) => m.missing_count > 0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Dataset Profiling Engine</h1>
        <p className="text-sm text-muted-foreground">
          Automated statistical summary, data type inference, and interactive distribution visualizations.
        </p>
      </div>

      {/* Dataset-level Statistics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Rows & Columns"
          value={`${summary.row_count.toLocaleString()} × ${summary.column_count}`}
          subtitle={`Memory: ${summary.memory_usage_mb} MB`}
          icon={<Layers className="h-4 w-4" />}
        />
        <StatCard
          label="Column Types"
          value={`${summary.numerical_count} Num / ${summary.categorical_count} Cat`}
          subtitle={`${summary.boolean_count} Bool • ${summary.datetime_count} Datetime`}
          icon={<Type className="h-4 w-4" />}
        />
        <StatCard
          label="Missing & Duplicates"
          value={`${summary.missing_cells_pct}% / ${summary.duplicate_rows}`}
          subtitle={`${summary.missing_values_total} missing cells • ${summary.duplicate_rows_pct}% duplicate rows`}
          accent={summary.missing_values_total > 0 ? "warning" : "success"}
          icon={<BarChart3 className="h-4 w-4" />}
        />
        <StatCard
          label="Constant & ID Columns"
          value={`${summary.constant_columns.length} / ${summary.potential_identifier_columns.length}`}
          subtitle={`All-unique columns: ${summary.unique_value_columns.length}`}
          icon={<Hash className="h-4 w-4" />}
        />
      </div>

      {/* Missing-value bar chart */}
      <Card>
        <CardHeader>
          <CardTitle>Missing Values Across Columns</CardTitle>
          <CardDescription>
            {missingCols.length > 0
              ? `${missingCols.length} column(s) contain missing observations.`
              : "Zero missing values across all columns."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {missingCols.length > 0 ? (
            <PlotlyChart
              height={260}
              data={[
                {
                  type: "bar",
                  x: missingCols.map((m: any) => m.column),
                  y: missingCols.map((m: any) => m.missing_pct),
                  text: missingCols.map((m: any) => `${m.missing_count} (${m.missing_pct}%)`),
                  textposition: "auto",
                  marker: { color: "#f59e0b" },
                },
              ]}
              layout={{
                yaxis: { title: "Missing (%)" },
                xaxis: { title: "Column" },
              }}
            />
          ) : (
            <div className="rounded-lg border border-dashed p-6 text-center text-xs text-muted-foreground">
              Dataset completeness is 100%.
            </div>
          )}
        </CardContent>
      </Card>

      {/* Column Explorer */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>Column-Level Statistical Deep Dive</CardTitle>
              <CardDescription>Select any column to inspect full statistics and charts.</CardDescription>
            </div>
            <div className="w-64">
              <Select value={activeCol?.column || ""} onChange={(e) => setSelectedCol(e.target.value)}>
                {columns.map((c: any) => (
                  <option key={c.column} value={c.column}>
                    {c.column} ({c.inferred_type})
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </CardHeader>
        {activeCol && (
          <CardContent className="space-y-6">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">{activeCol.inferred_type}</Badge>
              <Badge variant="outline">dtype: {activeCol.pandas_dtype}</Badge>
              <Badge variant="secondary">Unique: {activeCol.unique_count}</Badge>
              <Badge variant={activeCol.missing_count > 0 ? "warning" : "success"}>
                Missing: {activeCol.missing_count} ({activeCol.missing_pct}%)
              </Badge>
              {activeCol.is_constant && <Badge variant="warning">Constant Column</Badge>}
              {activeCol.is_empty && <Badge variant="danger">Empty Column</Badge>}
              {activeCol.is_potential_id && <Badge variant="outline">Potential Identifier</Badge>}
              {activeCol.mixed_types?.is_mixed && (
                <Badge variant="danger">
                  Mixed Types ({activeCol.mixed_types.invalid_numeric_count} non-numeric)
                </Badge>
              )}
            </div>

            {activeCol.numerical_stats ? (
              <>
                <div className="grid gap-3 grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 text-xs">
                  {[
                    ["Mean", activeCol.numerical_stats.mean?.toFixed(3), "central_tendency"],
                    ["Median", activeCol.numerical_stats.median?.toFixed(3), "central_tendency"],
                    ["Mode", activeCol.numerical_stats.mode?.toFixed(3) ?? "—", "central_tendency"],
                    ["Std Dev", activeCol.numerical_stats.std?.toFixed(3), "dispersion"],
                    ["Variance", activeCol.numerical_stats.variance?.toFixed(3), "dispersion"],
                    ["IQR", activeCol.numerical_stats.iqr?.toFixed(3), "quartiles_iqr"],
                    ["Min", activeCol.numerical_stats.min?.toFixed(3), undefined],
                    ["Q1 (25%)", activeCol.numerical_stats.q1?.toFixed(3), "quartiles_iqr"],
                    ["Q3 (75%)", activeCol.numerical_stats.q3?.toFixed(3), "quartiles_iqr"],
                    ["Max", activeCol.numerical_stats.max?.toFixed(3), undefined],
                    ["Skewness", activeCol.numerical_stats.skewness?.toFixed(3), "skewness_kurtosis"],
                    ["Kurtosis", activeCol.numerical_stats.kurtosis?.toFixed(3), "skewness_kurtosis"],
                  ].map(([lbl, val, topic]) => (
                    <div key={String(lbl)} className="rounded-lg border border-border p-3 bg-muted/20">
                      <div className="flex items-center gap-1 text-[11px] text-muted-foreground">
                        {lbl}
                        {topic && (
                          <InfoTooltip
                            title={String(lbl)}
                            text="Click to open detailed explanation and formula in Learning Hub."
                            topicId={String(topic)}
                          />
                        )}
                      </div>
                      <div className="mt-1 font-mono text-sm font-semibold">{val}</div>
                    </div>
                  ))}
                </div>

                {activeCol.chart && (
                  <div className="grid gap-4 lg:grid-cols-2">
                    <PlotlyChart
                      height={300}
                      data={[
                        {
                          type: "bar",
                          x: activeCol.chart.histogram.edges.slice(0, -1).map((e: number, i: number) =>
                            `${e.toFixed(1)}–${activeCol.chart.histogram.edges[i + 1].toFixed(1)}`
                          ),
                          y: activeCol.chart.histogram.counts,
                          marker: { color: "#2563eb" },
                        },
                      ]}
                      layout={{
                        title: `Histogram — ${activeCol.column}`,
                        yaxis: { title: "Frequency" },
                      }}
                    />
                    <PlotlyChart
                      height={300}
                      data={[
                        {
                          type: "box",
                          y: activeCol.chart.box_values,
                          name: activeCol.column,
                          boxpoints: "outliers",
                          marker: { color: "#0ea5e9" },
                        },
                      ]}
                      layout={{
                        title: `Box Plot — ${activeCol.column}`,
                        yaxis: { title: activeCol.column },
                      }}
                    />
                  </div>
                )}
              </>
            ) : activeCol.categorical_stats ? (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-4 text-xs">
                  <div className="rounded-lg border border-border p-3">
                    <div className="text-muted-foreground">Unique Categories</div>
                    <div className="mt-1 text-base font-bold">{activeCol.categorical_stats.unique_categories}</div>
                  </div>
                  <div className="rounded-lg border border-border p-3">
                    <div className="text-muted-foreground">Most Frequent</div>
                    <div className="mt-1 text-base font-bold truncate">
                      {activeCol.categorical_stats.most_frequent ?? "—"}
                    </div>
                  </div>
                  <div className="rounded-lg border border-border p-3">
                    <div className="text-muted-foreground">Cardinality Level</div>
                    <div className="mt-1 text-base font-bold capitalize">
                      {activeCol.categorical_stats.cardinality_level}
                    </div>
                  </div>
                  <div className="rounded-lg border border-border p-3">
                    <div className="text-muted-foreground">Inconsistent Groups</div>
                    <div className="mt-1 text-base font-bold">
                      {activeCol.categorical_stats.inconsistent_categories.length}
                    </div>
                  </div>
                </div>

                {activeCol.categorical_stats.inconsistent_categories.length > 0 && (
                  <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs">
                    <p className="font-semibold text-amber-700 dark:text-amber-300">
                      Potential Inconsistent Categories Detected:
                    </p>
                    <ul className="mt-1 list-disc pl-5 space-y-0.5">
                      {activeCol.categorical_stats.inconsistent_categories.map((g: any) => (
                        <li key={g.normalized}>
                          <code>{g.variants.join("  |  ")}</code>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {activeCol.chart && activeCol.chart.labels.length > 0 && (
                  <PlotlyChart
                    height={300}
                    data={[
                      {
                        type: "bar",
                        x: activeCol.chart.labels,
                        y: activeCol.chart.counts,
                        marker: { color: "#10b981" },
                      },
                    ]}
                    layout={{
                      title: `Category Frequencies — ${activeCol.column}`,
                      yaxis: { title: "Count" },
                    }}
                  />
                )}
              </div>
            ) : (
              <div className="text-xs text-muted-foreground">No statistical summary available for empty column.</div>
            )}
          </CardContent>
        )}
      </Card>

      {/* All Columns Summary Table */}
      <Card>
        <CardHeader>
          <CardTitle>All Columns Summary</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-auto rounded-lg border border-border">
            <table className="w-full text-left text-xs">
              <thead className="bg-muted">
                <tr className="border-b border-border">
                  <th className="p-2.5">Column</th>
                  <th className="p-2.5">Inferred Type</th>
                  <th className="p-2.5">Non-Null</th>
                  <th className="p-2.5">Missing</th>
                  <th className="p-2.5">Unique</th>
                  <th className="p-2.5">Flags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {columns.map((c: any) => (
                  <tr
                    key={c.column}
                    onClick={() => setSelectedCol(c.column)}
                    className={`cursor-pointer hover:bg-muted/50 ${
                      c.column === activeCol?.column ? "bg-primary/5" : ""
                    }`}
                  >
                    <td className="p-2.5 font-medium">{c.column}</td>
                    <td className="p-2.5">{c.inferred_type}</td>
                    <td className="p-2.5 font-mono">{c.non_null_count}</td>
                    <td className="p-2.5 font-mono">
                      {c.missing_count} ({c.missing_pct}%)
                    </td>
                    <td className="p-2.5 font-mono">{c.unique_count}</td>
                    <td className="p-2.5 space-x-1">
                      {c.is_constant && <Badge variant="warning">Constant</Badge>}
                      {c.is_potential_id && <Badge variant="outline">ID-like</Badge>}
                      {c.mixed_types?.is_mixed && <Badge variant="danger">Mixed</Badge>}
                      {c.categorical_stats?.inconsistent_categories?.length > 0 && (
                        <Badge variant="warning">Inconsistent Labels</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
