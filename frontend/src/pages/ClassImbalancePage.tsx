import React, { useEffect, useState } from "react";
import { AlertTriangle, Scale } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Select } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, mlApi, profilingApi } from "@/services/api";

export function ClassImbalancePage() {
  const { session } = useApp();
  const [columns, setColumns] = useState<string[]>([]);
  const [targetCol, setTargetCol] = useState("");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) return;
    profilingApi.getProfile(session.session_id).then((p) => {
      const catCols = p.columns
        .filter((c: any) => c.inferred_type !== "numerical" || c.unique_count <= 15)
        .map((c: any) => c.column);
      setColumns(catCols);
      const defaultCol =
        catCols.find((c: string) => c.toLowerCase().includes("status") || c.toLowerCase().includes("tier")) ||
        catCols[catCols.length - 1] ||
        "";
      setTargetCol(defaultCol);
    });
  }, [session?.session_id, session?.current_version]);

  useEffect(() => {
    if (!session || !targetCol) return;
    setError(null);
    mlApi
      .analyzeImbalance(session.session_id, targetCol)
      .then(setData)
      .catch((err) => {
        setData(null);
        setError(extractErrorMessage(err));
      });
  }, [session?.session_id, session?.current_version, targetCol]);

  if (!session) return <EmptyState />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            Class Imbalance Analysis
            <InfoTooltip
              title="Class Imbalance"
              text="Learn why imbalanced targets distort accuracy and why resampling must happen inside training folds only."
              topicId="class_imbalance"
            />
          </h1>
          <p className="text-sm text-muted-foreground">
            Inspect categorical target class distributions, imbalance ratios, and training-only resampling trade-offs.
          </p>
        </div>
        <div className="w-64">
          <Select value={targetCol} onChange={(e) => setTargetCol(e.target.value)}>
            <option value="">Select categorical target...</option>
            {columns.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Imbalance Ratio" value={`${data.imbalance_ratio}:1`} subtitle={`Severity: ${data.severity}`} accent={data.severity === "severe" ? "danger" : data.severity === "moderate" ? "warning" : "success"} icon={<Scale className="h-4 w-4" />} />
            <StatCard label="Majority Class" value={data.majority_class.label} subtitle={`${data.majority_class.count} rows (${data.majority_class.percentage}%)`} />
            <StatCard label="Minority Class" value={data.minority_class.label} subtitle={`${data.minority_class.count} rows (${data.minority_class.percentage}%)`} />
            <StatCard label="SMOTE Feasibility" value={data.smote_feasible ? "Feasible" : "Insufficient Samples"} subtitle={`${data.num_classes} classes • ${data.total_valid_records} valid rows`} accent={data.smote_feasible ? "success" : "warning"} />
          </div>

          <div className="rounded-xl border border-primary/30 bg-primary/5 p-4 text-xs">
            <strong>Leakage Prevention Rule: </strong>
            {data.leakage_rule}
          </div>

          {data.smote_warning && (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs">
              <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
              <span>{data.smote_warning}</span>
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Class Counts</CardTitle></CardHeader>
              <CardContent>
                <PlotlyChart
                  height={280}
                  data={[
                    {
                      type: "bar",
                      x: data.classes.map((c: any) => c.label),
                      y: data.classes.map((c: any) => c.count),
                      text: data.classes.map((c: any) => `${c.count} (${c.percentage}%)`),
                      textposition: "auto",
                      marker: { color: ["#2563eb", "#f59e0b", "#10b981", "#ef4444"] },
                    },
                  ]}
                  layout={{ yaxis: { title: "Records" } }}
                />
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Class Proportions</CardTitle></CardHeader>
              <CardContent>
                <PlotlyChart
                  height={280}
                  data={[
                    {
                      type: "pie",
                      labels: data.classes.map((c: any) => c.label),
                      values: data.classes.map((c: any) => c.count),
                      hole: 0.4,
                    },
                  ]}
                />
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Resampling & Cost-Sensitive Techniques</CardTitle>
              <CardDescription>Apply your chosen strategy inside ML Playground (applied strictly on training split).</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-2">
              {data.techniques.map((t: any) => (
                <div key={t.id} className="rounded-lg border border-border p-4 text-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{t.name}</span>
                    {t.recommended && <Badge variant="success">Recommended</Badge>}
                  </div>
                  <div>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400">Advantages:</span>
                    <ul className="list-disc pl-4 mt-0.5 text-muted-foreground">
                      {t.advantages.map((a: string, i: number) => <li key={i}>{a}</li>)}
                    </ul>
                  </div>
                  <div>
                    <span className="font-semibold text-amber-600 dark:text-amber-400">Disadvantages:</span>
                    <ul className="list-disc pl-4 mt-0.5 text-muted-foreground">
                      {t.disadvantages.map((d: string, i: number) => <li key={i}>{d}</li>)}
                    </ul>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
