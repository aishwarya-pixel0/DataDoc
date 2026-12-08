import React, { useEffect, useState } from "react";
import { CheckCircle2, Eye, Sliders } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { DataTable } from "@/components/common/DataTable";
import { EmptyState } from "@/components/common/EmptyState";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, preprocessingApi, profilingApi } from "@/services/api";

const OPERATIONS = [
  { group: "Numerical Transformations", value: "standard_scaler", label: "StandardScaler (Z-score)" },
  { group: "Numerical Transformations", value: "minmax_scaler", label: "MinMaxScaler (0–1)" },
  { group: "Numerical Transformations", value: "robust_scaler", label: "RobustScaler (Median/IQR)" },
  { group: "Numerical Transformations", value: "log_transform", label: "Log Transformation (log1p)" },
  { group: "Numerical Transformations", value: "sqrt_transform", label: "Square Root Transformation" },
  { group: "Numerical Transformations", value: "winsorize_clip", label: "Clipping / Winsorization" },
  { group: "Numerical Transformations", value: "to_numeric", label: "Convert Strings to Numeric" },
  { group: "Categorical Transformations", value: "one_hot_encode", label: "One-Hot Encoding" },
  { group: "Categorical Transformations", value: "ordinal_encode", label: "Ordinal Encoding (Custom Order)" },
  { group: "Categorical Transformations", value: "normalize_categories", label: "Category Normalization (Trim + Case)" },
  { group: "Categorical Transformations", value: "trim_whitespace", label: "Whitespace Removal" },
  { group: "Categorical Transformations", value: "case_normalize", label: "Case Normalization" },
  { group: "Categorical Transformations", value: "replace_categories", label: "Category Replacement Mapping" },
  { group: "Categorical Transformations", value: "rare_category_group", label: "Rare-Category Grouping" },
  { group: "General Operations", value: "rename_columns", label: "Rename Column" },
  { group: "General Operations", value: "remove_columns", label: "Remove Columns" },
  { group: "General Operations", value: "change_dtype", label: "Change Data Type" },
  { group: "General Operations", value: "filter_records", label: "Filter Records" },
  { group: "General Operations", value: "replace_values", label: "Replace Values" },
  { group: "General Operations", value: "convert_date_format", label: "Convert Date Format" },
];

export function PreprocessingPage() {
  const { session, setSession, addToast } = useApp();
  const [columns, setColumns] = useState<any[]>([]);
  const [operation, setOperation] = useState("normalize_categories");
  const [selectedCols, setSelectedCols] = useState<string[]>([]);
  const [params, setParams] = useState<Record<string, any>>({
    case: "title",
    drop_first: false,
    shift_if_negative: false,
    lower_quantile: 0.01,
    upper_quantile: 0.99,
    min_freq: 0.03,
    other_label: "Other",
    target_dtype: "float",
    operator: "not_null",
    value: "",
    old_value: "",
    new_value: "",
    output_format: "%Y-%m-%d",
    ordinal_order_text: "",
    replace_from: "",
    replace_to: "",
    rename_to: "",
  });

  const [previewData, setPreviewData] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!session) return;
    profilingApi.getProfile(session.session_id).then((p) => {
      setColumns(p.columns || []);
      setPreviewData(null);
    });
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;

  const toggleCol = (col: string) => {
    setSelectedCols((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    );
  };

  const buildPayloadParams = () => {
    const out: Record<string, any> = { ...params };
    if (operation === "ordinal_encode" && params.ordinal_order_text) {
      out.order = params.ordinal_order_text.split(",").map((s: string) => s.trim()).filter(Boolean);
    }
    if (operation === "replace_categories" && params.replace_from) {
      out.mapping = { [params.replace_from]: params.replace_to };
    }
    if (operation === "rename_columns" && selectedCols[0] && params.rename_to) {
      out.rename_map = { [selectedCols[0]]: params.rename_to };
    }
    return out;
  };

  const handlePreview = async () => {
    setSubmitting(true);
    try {
      const res = await preprocessingApi.preview(session.session_id, {
        operation,
        columns: selectedCols,
        params: buildPayloadParams(),
      });
      setPreviewData(res);
    } catch (err) {
      addToast({ title: "Preview failed", description: extractErrorMessage(err), variant: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  const handleApply = async () => {
    setSubmitting(true);
    try {
      const res = await preprocessingApi.apply(session.session_id, {
        operation,
        columns: selectedCols,
        params: buildPayloadParams(),
      });
      setSession(res.session);
      setPreviewData(null);
      setSelectedCols([]);
      addToast({
        title: "Transformation applied",
        description: "Recorded in Transformation History & Python pipeline.",
        variant: "success",
      });
    } catch (err) {
      addToast({ title: "Transformation failed", description: extractErrorMessage(err), variant: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          Interactive Data Preprocessing
          <InfoTooltip
            title="Feature Scaling & Encoding"
            text="Learn when to use StandardScaler, RobustScaler, One-Hot, or Ordinal encoding."
            topicId="feature_scaling"
          />
        </h1>
        <p className="text-sm text-muted-foreground">
          Preview transformations before applying, validate prerequisites, and generate reproducible Python code.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-primary" />
            Configure Transformation
          </CardTitle>
          <CardDescription>
            Every operation displays original data, explanation, expected impact, and preview before confirmation.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="text-xs font-medium">Operation</label>
              <Select value={operation} onChange={(e) => { setOperation(e.target.value); setPreviewData(null); }} className="mt-1">
                {["Numerical Transformations", "Categorical Transformations", "General Operations"].map((grp) => (
                  <optgroup key={grp} label={grp}>
                    {OPERATIONS.filter((o) => o.group === grp).map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </optgroup>
                ))}
              </Select>
            </div>

            {/* Dynamic Parameter Inputs */}
            {["normalize_categories", "case_normalize"].includes(operation) && (
              <div>
                <label className="text-xs font-medium">Target Case</label>
                <Select value={params.case} onChange={(e) => setParams({ ...params, case: e.target.value })} className="mt-1">
                  <option value="title">Title Case</option>
                  <option value="lower">lowercase</option>
                  <option value="upper">UPPERCASE</option>
                </Select>
              </div>
            )}

            {operation === "one_hot_encode" && (
              <div className="flex items-end pb-2">
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input type="checkbox" checked={params.drop_first} onChange={(e) => setParams({ ...params, drop_first: e.target.checked })} />
                  Drop first dummy column (avoid collinearity)
                </label>
              </div>
            )}

            {operation === "log_transform" && (
              <div className="flex items-end pb-2">
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input type="checkbox" checked={params.shift_if_negative} onChange={(e) => setParams({ ...params, shift_if_negative: e.target.checked })} />
                  Shift negative values automatically (x + |min| + 1)
                </label>
              </div>
            )}

            {operation === "ordinal_encode" && (
              <div>
                <label className="text-xs font-medium">Category Order (comma-separated low → high)</label>
                <Input placeholder="e.g. Low, Medium, High" value={params.ordinal_order_text} onChange={(e) => setParams({ ...params, ordinal_order_text: e.target.value })} className="mt-1" />
              </div>
            )}

            {operation === "rare_category_group" && (
              <div>
                <label className="text-xs font-medium">Minimum Frequency Ratio (e.g. 0.03 = 3%)</label>
                <Input type="number" step="0.01" min="0.005" max="0.4" value={params.min_freq} onChange={(e) => setParams({ ...params, min_freq: Number(e.target.value) })} className="mt-1" />
              </div>
            )}

            {operation === "winsorize_clip" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium">Lower Quantile</label>
                  <Input type="number" step="0.01" min="0" max="0.4" value={params.lower_quantile} onChange={(e) => setParams({ ...params, lower_quantile: Number(e.target.value) })} className="mt-1" />
                </div>
                <div>
                  <label className="text-xs font-medium">Upper Quantile</label>
                  <Input type="number" step="0.01" min="0.6" max="1" value={params.upper_quantile} onChange={(e) => setParams({ ...params, upper_quantile: Number(e.target.value) })} className="mt-1" />
                </div>
              </div>
            )}

            {operation === "replace_categories" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium">Original Category</label>
                  <Input placeholder="e.g. CS" value={params.replace_from} onChange={(e) => setParams({ ...params, replace_from: e.target.value })} className="mt-1" />
                </div>
                <div>
                  <label className="text-xs font-medium">Replacement</label>
                  <Input placeholder="e.g. Computer Science" value={params.replace_to} onChange={(e) => setParams({ ...params, replace_to: e.target.value })} className="mt-1" />
                </div>
              </div>
            )}

            {operation === "rename_columns" && (
              <div>
                <label className="text-xs font-medium">New Name (for 1st selected column)</label>
                <Input placeholder="New column name" value={params.rename_to} onChange={(e) => setParams({ ...params, rename_to: e.target.value })} className="mt-1" />
              </div>
            )}

            {operation === "change_dtype" && (
              <div>
                <label className="text-xs font-medium">Target Data Type</label>
                <Select value={params.target_dtype} onChange={(e) => setParams({ ...params, target_dtype: e.target.value })} className="mt-1">
                  <option value="float">float</option>
                  <option value="int">int</option>
                  <option value="string">string</option>
                  <option value="boolean">boolean</option>
                  <option value="datetime">datetime</option>
                </Select>
              </div>
            )}

            {operation === "filter_records" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium">Operator</label>
                  <Select value={params.operator} onChange={(e) => setParams({ ...params, operator: e.target.value })} className="mt-1">
                    <option value="not_null">Is Not Null</option>
                    <option value="==">Equals (==)</option>
                    <option value="!=">Not Equals (!=)</option>
                    <option value=">">Greater (&gt;)</option>
                    <option value=">=">Greater/Equal (&gt;=)</option>
                    <option value="<">Less (&lt;)</option>
                    <option value="<=">Less/Equal (&lt;=)</option>
                    <option value="contains">Contains Text</option>
                  </Select>
                </div>
                {params.operator !== "not_null" && (
                  <div>
                    <label className="text-xs font-medium">Value</label>
                    <Input value={params.value} onChange={(e) => setParams({ ...params, value: e.target.value })} className="mt-1" />
                  </div>
                )}
              </div>
            )}

            {operation === "replace_values" && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium">Find Value</label>
                  <Input value={params.old_value} onChange={(e) => setParams({ ...params, old_value: e.target.value })} className="mt-1" />
                </div>
                <div>
                  <label className="text-xs font-medium">Replace With</label>
                  <Input value={params.new_value} onChange={(e) => setParams({ ...params, new_value: e.target.value })} className="mt-1" />
                </div>
              </div>
            )}

            {operation === "convert_date_format" && (
              <div>
                <label className="text-xs font-medium">Output strftime Format</label>
                <Input value={params.output_format} onChange={(e) => setParams({ ...params, output_format: e.target.value })} className="mt-1" />
              </div>
            )}
          </div>

          {/* Column Selection */}
          <div>
            <label className="text-xs font-medium">Select Columns</label>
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
                  {c.column} <span className="opacity-65">({c.inferred_type})</span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button variant="outline" disabled={submitting} onClick={handlePreview}>
              <Eye className="h-4 w-4" />
              Generate Preview
            </Button>
            <Button disabled={submitting} onClick={handleApply}>
              <CheckCircle2 className="h-4 w-4" />
              Confirm & Apply
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Preview Panel */}
      {previewData && (
        <Card className="border-primary/40">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>{previewData.preview.title} — Preview</CardTitle>
                <CardDescription className="mt-1">{previewData.preview.explanation}</CardDescription>
              </div>
              <Badge variant="default">
                Shape: {previewData.preview.rows_before}×{previewData.preview.cols_before} →{" "}
                {previewData.preview.rows_after}×{previewData.preview.cols_after}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground mt-2">
              <strong>Expected Impact:</strong> {previewData.preview.expected_impact}
            </p>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="mb-1.5 text-xs font-semibold">Original Sample</p>
                <DataTable
                  columns={Object.keys(previewData.preview.original_sample[0] || {})}
                  records={previewData.preview.original_sample}
                  maxHeight="240px"
                />
              </div>
              <div>
                <p className="mb-1.5 text-xs font-semibold">Transformed Sample</p>
                <DataTable
                  columns={Object.keys(previewData.preview.transformed_sample[0] || {})}
                  records={previewData.preview.transformed_sample}
                  maxHeight="240px"
                />
              </div>
            </div>
            <CodeViewer code={previewData.python_code} title="Generated Transformation Code" />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
