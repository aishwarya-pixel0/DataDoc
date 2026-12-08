import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Database,
  FileWarning,
  FlaskConical,
  Layers,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, profilingApi, qualityApi, recommendationsApi } from "@/services/api";

export function OverviewPage() {
  const { session, setSession, addToast } = useApp();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [profile, setProfile] = useState<any>(null);
  const [quality, setQuality] = useState<any>(null);
  const [recData, setRecData] = useState<any>(null);
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("active");
  const [targetCol, setTargetCol] = useState("");
  const [applyingId, setApplyingId] = useState<string | null>(null);

  const fetchOverview = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const [p, q, r] = await Promise.all([
        profilingApi.getProfile(session.session_id),
        qualityApi.getAssessment(session.session_id),
        recommendationsApi.getAll(session.session_id, {
          target_column: targetCol || undefined,
          category: categoryFilter,
          severity: severityFilter,
          status: statusFilter,
        }),
      ]);
      setProfile(p);
      setQuality(q);
      setRecData(r);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, [session?.session_id, session?.current_version, categoryFilter, severityFilter, statusFilter, targetCol]);

  if (!session) {
    return <EmptyState />;
  }

  const handleApplyRec = async (recId: string) => {
    setApplyingId(recId);
    try {
      const res = await recommendationsApi.apply(session.session_id, recId, targetCol || undefined);
      setSession(res.session);
      addToast({ title: "Recommendation applied", description: "Recorded in Transformation History.", variant: "success" });
    } catch (err) {
      addToast({ title: "Could not apply recommendation", description: extractErrorMessage(err), variant: "error" });
    } finally {
      setApplyingId(null);
    }
  };

  const handleDismiss = async (recId: string) => {
    try {
      await recommendationsApi.dismiss(session.session_id, recId);
      addToast({ title: "Recommendation dismissed", variant: "info" });
      fetchOverview();
    } catch (err) {
      addToast({ title: "Dismiss failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  const handleRevisit = async (recId: string) => {
    try {
      await recommendationsApi.revisit(session.session_id, recId);
      addToast({ title: "Recommendation restored to active", variant: "info" });
      fetchOverview();
    } catch (err) {
      addToast({ title: "Revisit failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  const summary = profile?.summary;
  const recommendations = recData?.filtered_recommendations || [];
  const allCols: string[] = profile?.columns?.map((c: any) => c.column) || [];

  const sevVariant = (s: string) =>
    s === "high" ? "danger" : s === "medium" ? "warning" : "secondary";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dataset Overview & Recommendations</h1>
          <p className="text-sm text-muted-foreground">
            Diagnostic summary and evidence-backed recommendations for <strong>{session.filename}</strong>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => navigate("/app/profiling")}>
            Full Profiling
          </Button>
          <Button size="sm" onClick={() => navigate("/app/ml")}>
            <FlaskConical className="h-4 w-4" />
            Open ML Playground
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={fetchOverview} />}

      {loading && !profile ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : (
        summary && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Dataset Shape"
              value={`${summary.row_count.toLocaleString()} × ${summary.column_count}`}
              subtitle={`${summary.numerical_count} numerical, ${summary.categorical_count} categorical`}
              icon={<Database className="h-4 w-4" />}
            />
            <StatCard
              label="Heuristic Quality Score"
              value={quality ? `${quality.overall_score.toFixed(1)} / 100` : "—"}
              subtitle="Structural quality indicator (not ML guarantee)"
              accent={
                quality?.overall_score >= 85
                  ? "success"
                  : quality?.overall_score >= 65
                  ? "warning"
                  : "danger"
              }
              icon={<ShieldCheck className="h-4 w-4" />}
              tooltip={
                <InfoTooltip
                  title="Heuristic Quality Score"
                  text="Weighted average of Completeness, Uniqueness, Consistency, and optional user-defined Validity rules."
                />
              }
            />
            <StatCard
              label="Missing Cells"
              value={`${summary.missing_values_total.toLocaleString()} (${summary.missing_cells_pct}%)`}
              subtitle={`Across ${profile.missing_distribution.filter((m: any) => m.missing_count > 0).length} column(s)`}
              accent={summary.missing_values_total > 0 ? "warning" : "success"}
              icon={<FileWarning className="h-4 w-4" />}
              tooltip={
                <InfoTooltip
                  title="Missing Data"
                  text="Understanding whether data is MCAR, MAR, or MNAR helps choose between imputation and removal."
                  topicId="missing_data"
                />
              }
            />
            <StatCard
              label="Exact Duplicates"
              value={`${summary.duplicate_rows.toLocaleString()} (${summary.duplicate_rows_pct}%)`}
              subtitle={`${summary.constant_columns.length} constant • ${summary.potential_identifier_columns.length} ID-like`}
              accent={summary.duplicate_rows > 0 ? "warning" : "success"}
              icon={<Layers className="h-4 w-4" />}
            />
          </div>
        )
      )}

      {/* Intelligent Recommendation Engine */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary" />
                Intelligent Recommendation Engine
              </CardTitle>
              <CardDescription className="mt-1">
                Dynamically derived from statistical profiling. Review evidence before confirming any action.
              </CardDescription>
            </div>
            {recData && (
              <div className="flex items-center gap-2 text-xs">
                <Badge variant="default">{recData.active_count} Active</Badge>
                <Badge variant="success">{recData.applied_count} Applied</Badge>
                <Badge variant="outline">{recData.dismissed_count} Dismissed</Badge>
              </div>
            )}
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="text-[11px] font-medium text-muted-foreground">Optional Target Column</label>
              <Select value={targetCol} onChange={(e) => setTargetCol(e.target.value)} className="mt-1">
                <option value="">None selected</option>
                {allCols.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-[11px] font-medium text-muted-foreground">Category</label>
              <Select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)} className="mt-1">
                <option value="all">All Categories</option>
                <option value="missing_values">Missing Values</option>
                <option value="duplicates">Duplicates</option>
                <option value="consistency">Consistency</option>
                <option value="scaling">Scaling & Outliers</option>
                <option value="encoding">Encoding</option>
                <option value="feature_selection">Feature Selection</option>
                <option value="class_imbalance">Class Imbalance</option>
                <option value="type_conversion">Type Conversion</option>
              </Select>
            </div>
            <div>
              <label className="text-[11px] font-medium text-muted-foreground">Severity</label>
              <Select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="mt-1">
                <option value="all">All Severities</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </Select>
            </div>
            <div>
              <label className="text-[11px] font-medium text-muted-foreground">Status</label>
              <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="mt-1">
                <option value="active">Active</option>
                <option value="all">All</option>
                <option value="applied">Applied</option>
                <option value="dismissed">Dismissed</option>
              </Select>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {recommendations.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
              No recommendations match the current filters.
            </div>
          ) : (
            recommendations.map((rec: any) => (
              <div
                key={rec.id}
                className="rounded-xl border border-border bg-background/60 p-4 transition-colors hover:border-primary/40"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={sevVariant(rec.severity)}>{rec.severity.toUpperCase()}</Badge>
                      <Badge variant="outline">{rec.category.replace("_", " ")}</Badge>
                      {rec.affected_columns?.length > 0 && (
                        <Badge variant="secondary" className="font-mono">
                          {rec.affected_columns.join(", ")}
                        </Badge>
                      )}
                      {rec.status === "applied" && <Badge variant="success">Applied</Badge>}
                      {rec.status === "dismissed" && <Badge variant="outline">Dismissed</Badge>}
                    </div>
                    <h4 className="text-sm font-semibold">{rec.recommended_action}</h4>
                  </div>

                  <div className="flex items-center gap-2">
                    {rec.status === "active" &&
                      rec.action_spec &&
                      rec.action_spec.module !== "class_imbalance" && (
                        <Button
                          size="sm"
                          disabled={applyingId === rec.id}
                          onClick={() => handleApplyRec(rec.id)}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {applyingId === rec.id ? "Applying..." : "Confirm & Apply"}
                        </Button>
                      )}
                    {rec.action_spec?.module === "class_imbalance" && (
                      <Button size="sm" variant="secondary" onClick={() => navigate("/app/imbalance")}>
                        Analyze Imbalance
                      </Button>
                    )}
                    {rec.status === "active" && (
                      <Button size="sm" variant="ghost" onClick={() => handleDismiss(rec.id)}>
                        <XCircle className="h-3.5 w-3.5" />
                        Dismiss
                      </Button>
                    )}
                    {rec.status === "dismissed" && (
                      <Button size="sm" variant="outline" onClick={() => handleRevisit(rec.id)}>
                        Revisit
                      </Button>
                    )}
                  </div>
                </div>

                <div className="mt-3 grid gap-2 text-xs text-muted-foreground md:grid-cols-2">
                  <div className="rounded-md bg-muted/50 p-2.5">
                    <span className="font-semibold text-foreground">Statistical Evidence: </span>
                    {rec.evidence}
                  </div>
                  <div className="rounded-md bg-muted/50 p-2.5">
                    <span className="font-semibold text-foreground">Why it matters: </span>
                    {rec.explanation}
                  </div>
                </div>

                <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[11px] text-muted-foreground">
                  <span>
                    <strong>Alternatives:</strong> {rec.alternative_actions.join(" • ")}
                  </span>
                  <span className="flex items-center gap-1 text-amber-600 dark:text-amber-400">
                    <AlertTriangle className="h-3 w-3 shrink-0" />
                    <strong>Limitation:</strong> {rec.limitations}
                  </span>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
