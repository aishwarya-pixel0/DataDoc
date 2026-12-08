import React, { useEffect, useState } from "react";
import { AlertCircle, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select, Skeleton } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, profilingApi, qualityApi } from "@/services/api";

export function QualityPage() {
  const { session, addToast } = useApp();
  const [quality, setQuality] = useState<any>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Rule builder state
  const [rules, setRules] = useState<any[]>([]);
  const [ruleType, setRuleType] = useState("numeric_range");
  const [ruleColumn, setRuleColumn] = useState("");
  const [minVal, setMinVal] = useState("");
  const [maxVal, setMaxVal] = useState("");
  const [allowedCats, setAllowedCats] = useState("");

  // Weights state
  const [weights, setWeights] = useState<Record<string, number>>({
    completeness: 0.3,
    uniqueness: 0.25,
    consistency: 0.25,
    validity: 0.2,
  });

  const loadQuality = async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const [q, p] = await Promise.all([
        qualityApi.getAssessment(session.session_id),
        profilingApi.getProfile(session.session_id),
      ]);
      setQuality(q);
      setRules(q.validation_rules || []);
      if (q.weights) setWeights(q.weights);
      const cols = p.columns.map((c: any) => c.column);
      setColumns(cols);
      if (cols.length && !ruleColumn) setRuleColumn(cols[0]);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQuality();
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;
  if (loading && !quality) return <Skeleton className="h-96 w-full" />;
  if (error) return <ErrorBanner message={error} onRetry={loadQuality} />;
  if (!quality) return null;

  const handleAddRule = async () => {
    if (!ruleColumn) return;
    const newRule: any = {
      id: `rule_${Date.now()}`,
      rule_type: ruleType,
      column: ruleColumn,
    };
    if (ruleType === "numeric_range") {
      if (minVal !== "") newRule.min_value = Number(minVal);
      if (maxVal !== "") newRule.max_value = Number(maxVal);
    } else if (ruleType === "allowed_categories") {
      newRule.allowed_values = allowedCats
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    }
    const updated = [...rules, newRule];
    try {
      const res = await qualityApi.saveRules(session.session_id, updated);
      setRules(res.validation_rules);
      setQuality(res);
      setMinVal("");
      setMaxVal("");
      setAllowedCats("");
      addToast({ title: "Validation rule added & Validity evaluated", variant: "success" });
    } catch (err) {
      addToast({ title: "Failed to save rule", description: extractErrorMessage(err), variant: "error" });
    }
  };

  const handleRemoveRule = async (idx: number) => {
    const updated = rules.filter((_, i) => i !== idx);
    try {
      const res = await qualityApi.saveRules(session.session_id, updated);
      setRules(res.validation_rules);
      setQuality(res);
    } catch (err) {
      addToast({ title: "Failed to remove rule", description: extractErrorMessage(err), variant: "error" });
    }
  };

  const handleRecalculateWeights = async () => {
    try {
      const res = await qualityApi.evaluateWithWeights(session.session_id, weights);
      setQuality(res);
      addToast({ title: "Updated scoring weights", variant: "success" });
    } catch (err) {
      addToast({ title: "Recalculation failed", description: extractErrorMessage(err), variant: "error" });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Transparent Data Quality Assessment</h1>
        <p className="text-sm text-muted-foreground">
          {quality.label} across Completeness, Uniqueness, Consistency, and configurable Validity rules.
        </p>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-3 rounded-xl border border-primary/30 bg-primary/5 p-4 text-xs">
        <AlertCircle className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold text-foreground">{quality.label}: </span>
          <span className="text-muted-foreground">{quality.disclaimer}</span>
        </div>
      </div>

      {/* Score Banner + Dimensions */}
      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-1 flex flex-col justify-center items-center p-6 text-center">
          <ShieldCheck className="h-8 w-8 text-primary mb-2" />
          <div className="text-xs font-medium text-muted-foreground">Overall Score</div>
          <div className="mt-1 text-4xl font-extrabold text-primary">
            {quality.overall_score.toFixed(1)}
          </div>
          <div className="text-xs text-muted-foreground">/ 100</div>
        </Card>

        <div className="lg:col-span-4 grid gap-4 sm:grid-cols-2">
          {quality.dimensions.map((d: any) => (
            <Card key={d.key}>
              <CardContent className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold">{d.name}</span>
                  {d.status === "not_evaluated" ? (
                    <Badge variant="outline">Not Evaluated</Badge>
                  ) : (
                    <Badge
                      variant={
                        d.score >= 85 ? "success" : d.score >= 65 ? "warning" : "danger"
                      }
                    >
                      {d.score.toFixed(1)} / 100
                    </Badge>
                  )}
                </div>
                <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                  <div
                    className="h-full bg-primary transition-all"
                    style={{ width: `${d.score ?? 0}%` }}
                  />
                </div>
                <p className="text-xs text-muted-foreground">{d.details}</p>
                <div className="text-[11px] font-mono text-muted-foreground">
                  Configured weight: {d.weight} • Normalized active weight: {d.normalized_weight}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* Formula Explanation + Weight Config */}
      <Card>
        <CardHeader>
          <CardTitle>Score Formula & Configurable Weights</CardTitle>
          <CardDescription className="font-mono text-xs">{quality.formula_explanation}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-4">
          {["completeness", "uniqueness", "consistency", "validity"].map((k) => (
            <div key={k} className="w-32">
              <label className="text-xs font-medium capitalize">{k}</label>
              <Input
                type="number"
                step="0.05"
                min="0"
                max="1"
                value={weights[k]}
                onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })}
                className="mt-1"
              />
            </div>
          ))}
          <Button size="sm" onClick={handleRecalculateWeights}>
            Apply Weights
          </Button>
        </CardContent>
      </Card>

      {/* Custom Domain Validation Rules */}
      <Card>
        <CardHeader>
          <CardTitle>Domain Validation Rules (Validity Dimension)</CardTitle>
          <CardDescription>
            Define acceptable numeric ranges, required columns, allowed categories, or unique identifiers.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 items-end">
            <div>
              <label className="text-xs font-medium">Rule Type</label>
              <Select value={ruleType} onChange={(e) => setRuleType(e.target.value)} className="mt-1">
                <option value="numeric_range">Numeric Range</option>
                <option value="required_column">Required Column (Non-Null)</option>
                <option value="allowed_categories">Allowed Categories</option>
                <option value="unique_identifier">Unique Identifier</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Column</label>
              <Select value={ruleColumn} onChange={(e) => setRuleColumn(e.target.value)} className="mt-1">
                {columns.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            </div>
            {ruleType === "numeric_range" && (
              <>
                <div>
                  <label className="text-xs font-medium">Min Value</label>
                  <Input type="number" value={minVal} onChange={(e) => setMinVal(e.target.value)} className="mt-1" />
                </div>
                <div>
                  <label className="text-xs font-medium">Max Value</label>
                  <Input type="number" value={maxVal} onChange={(e) => setMaxVal(e.target.value)} className="mt-1" />
                </div>
              </>
            )}
            {ruleType === "allowed_categories" && (
              <div className="sm:col-span-2">
                <label className="text-xs font-medium">Allowed Values (comma-separated)</label>
                <Input
                  placeholder="e.g. Online, Hybrid, In-Person"
                  value={allowedCats}
                  onChange={(e) => setAllowedCats(e.target.value)}
                  className="mt-1"
                />
              </div>
            )}
            <div>
              <Button size="sm" onClick={handleAddRule}>
                <Plus className="h-4 w-4" />
                Add Rule
              </Button>
            </div>
          </div>

          {rules.length > 0 && (
            <div className="space-y-2">
              {rules.map((r, i) => (
                <div key={r.id || i} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs">
                  <span>
                    <Badge variant="outline" className="mr-2">{r.rule_type}</Badge>
                    <strong>{r.column}</strong>
                    {r.rule_type === "numeric_range" && ` in [${r.min_value ?? "-∞"}, ${r.max_value ?? "+∞"}]`}
                    {r.rule_type === "allowed_categories" && ` ∈ {${(r.allowed_values || []).join(", ")}}`}
                  </span>
                  <Button size="sm" variant="ghost" onClick={() => handleRemoveRule(i)}>
                    <Trash2 className="h-3.5 w-3.5 text-destructive" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Detected Issues */}
      <Card>
        <CardHeader>
          <CardTitle>Detected Issues ({quality.issues.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {quality.issues.length === 0 ? (
            <p className="text-sm text-muted-foreground">No structural or validation issues detected.</p>
          ) : (
            <div className="space-y-2">
              {quality.issues.map((iss: any) => (
                <div key={iss.id} className="rounded-lg border border-border p-3 text-xs space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        iss.severity === "high" ? "danger" : iss.severity === "medium" ? "warning" : "secondary"
                      }
                    >
                      {iss.severity.toUpperCase()}
                    </Badge>
                    <Badge variant="outline">{iss.dimension}</Badge>
                    {iss.column && <Badge variant="secondary">{iss.column}</Badge>}
                    <span className="text-muted-foreground font-mono">
                      Affected records: {iss.affected_records}
                    </span>
                  </div>
                  <p className="font-medium text-foreground">{iss.description}</p>
                  <p className="text-muted-foreground">Recommended: {iss.recommended_action}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
