import React, { useEffect, useState } from "react";
import { FlaskConical, Play, ShieldCheck } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { InfoTooltip } from "@/components/common/InfoTooltip";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { StatCard } from "@/components/common/StatCard";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { extractErrorMessage, mlApi, profilingApi } from "@/services/api";

export function MLPlaygroundPage() {
  const { session, addToast } = useApp();
  const [columns, setColumns] = useState<any[]>([]);
  const [modelsCatalog, setModelsCatalog] = useState<{ classification: any[]; regression: any[] }>({
    classification: [],
    regression: [],
  });

  const [taskType, setTaskType] = useState<"classification" | "regression">("classification");
  const [targetColumn, setTargetColumn] = useState("");
  const [featureColumns, setFeatureColumns] = useState<string[]>([]);
  const [modelName, setModelName] = useState("logistic_regression");
  const [compareModels, setCompareModels] = useState<string[]>(["random_forest", "decision_tree"]);
  const [testSize, setTestSize] = useState(0.2);
  const [randomState, setRandomState] = useState(42);
  const [numImputer, setNumImputer] = useState("median");
  const [catImputer, setCatImputer] = useState("most_frequent");
  const [scaler, setScaler] = useState("standard");
  const [encoder, setEncoder] = useState("onehot");
  const [resampling, setResampling] = useState("none");
  const [hyperparamA, setHyperparamA] = useState<string>("");

  const [training, setTraining] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    mlApi.listModels().then(setModelsCatalog).catch(() => {});
  }, []);

  useEffect(() => {
    if (!session) return;
    profilingApi.getProfile(session.session_id).then((p) => {
      const cols = p.columns || [];
      setColumns(cols);
      const colNames = cols.map((c: any) => c.column);
      const idCols = new Set(p.summary.potential_identifier_columns || []);
      const defaultTarget = colNames[colNames.length - 1] || "";
      setTargetColumn(defaultTarget);
      const targetMeta = cols.find((c: any) => c.column === defaultTarget);
      if (targetMeta?.inferred_type === "numerical" && targetMeta.unique_count > 12) {
        setTaskType("regression");
        setModelName("linear_regression");
        setCompareModels(["ridge", "random_forest_regressor"]);
      } else {
        setTaskType("classification");
        setModelName("logistic_regression");
        setCompareModels(["random_forest", "decision_tree"]);
      }
      setFeatureColumns(colNames.filter((c: string) => c !== defaultTarget && !idCols.has(c)));
    });
  }, [session?.session_id, session?.current_version]);

  if (!session) return <EmptyState />;

  const availableModels = taskType === "classification" ? modelsCatalog.classification : modelsCatalog.regression;

  const handleTaskChange = (nextTask: "classification" | "regression") => {
    setTaskType(nextTask);
    setHyperparamA("");
    if (nextTask === "classification") {
      setModelName("logistic_regression");
      setCompareModels(["random_forest", "decision_tree"]);
    } else {
      setModelName("linear_regression");
      setCompareModels(["ridge", "random_forest_regressor"]);
      setResampling("none");
    }
  };

  const toggleFeature = (col: string) => {
    setFeatureColumns((prev) =>
      prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]
    );
  };

  const toggleCompareModel = (id: string) => {
    setCompareModels((prev) =>
      prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]
    );
  };

  const handleTrain = async () => {
    setTraining(true);
    setError(null);
    const hyperparameters: Record<string, any> = {};
    if (hyperparamA !== "") {
      if (modelName === "logistic_regression" || modelName === "svm") hyperparameters.C = Number(hyperparamA);
      if (modelName === "knn") hyperparameters.n_neighbors = Number(hyperparamA);
      if (modelName === "random_forest" || modelName === "random_forest_regressor") hyperparameters.n_estimators = Number(hyperparamA);
      if (modelName === "decision_tree" || modelName === "decision_tree_regressor") hyperparameters.max_depth = Number(hyperparamA);
      if (modelName === "ridge") hyperparameters.alpha = Number(hyperparamA);
    }

    try {
      const res = await mlApi.train(session.session_id, {
        target_column: targetColumn,
        feature_columns: featureColumns,
        task_type: taskType,
        model_name: modelName,
        test_size: testSize,
        random_state: randomState,
        hyperparameters,
        num_imputer: numImputer,
        cat_imputer: catImputer,
        scaler,
        encoder,
        resampling: taskType === "classification" ? resampling : "none",
        compare_models: compareModels,
      });
      setResult(res);
      addToast({ title: "Experiment completed", description: "Leakage-safe pipeline evaluated on held-out test set.", variant: "success" });
    } catch (err) {
      const msg = extractErrorMessage(err);
      setError(msg);
      addToast({ title: "Training failed", description: msg, variant: "error" });
    } finally {
      setTraining(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          Leakage-Safe Machine Learning Playground
          <InfoTooltip
            title="Data Leakage & Pipelines"
            text="Learn why splitting first and fitting preprocessing inside Scikit-learn Pipelines prevents test-set leakage."
            topicId="data_leakage"
          />
        </h1>
        <p className="text-sm text-muted-foreground">
          Train, evaluate, and compare models on an isolated held-out test set using Scikit-learn & Imbalanced-learn Pipelines.
        </p>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs">
        <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
        <span>
          <strong>Exploratory vs ML Pipeline Separation:</strong> All imputers, scalers, encoders, and training resamplers
          configured below are fit <strong>strictly on the training split</strong> after <code>train_test_split</code>.
        </span>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Experiment Config */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-primary" />
            Experiment Configuration
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="text-xs font-medium">Task Type</label>
              <Select value={taskType} onChange={(e) => handleTaskChange(e.target.value as any)} className="mt-1">
                <option value="classification">Classification</option>
                <option value="regression">Regression</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Target Variable</label>
              <Select
                value={targetColumn}
                onChange={(e) => {
                  const t = e.target.value;
                  setTargetColumn(t);
                  setFeatureColumns((prev) => prev.filter((c) => c !== t));
                }}
                className="mt-1"
              >
                {columns.map((c: any) => (
                  <option key={c.column} value={c.column}>{c.column}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Primary Algorithm</label>
              <Select value={modelName} onChange={(e) => { setModelName(e.target.value); setHyperparamA(""); }} className="mt-1">
                {availableModels.map((m) => (
                  <option key={m.id} value={m.id}>{m.label}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">
                {modelName === "knn"
                  ? "n_neighbors (default 5)"
                  : modelName.includes("random_forest")
                  ? "n_estimators (default 100)"
                  : modelName.includes("decision_tree")
                  ? "max_depth (optional)"
                  : modelName === "ridge"
                  ? "alpha (default 1.0)"
                  : modelName === "logistic_regression" || modelName === "svm"
                  ? "C regularization (default 1.0)"
                  : "Hyperparameter"}
              </label>
              <Input
                type="number"
                step="any"
                placeholder="Default"
                value={hyperparamA}
                disabled={modelName === "linear_regression" || modelName === "naive_bayes"}
                onChange={(e) => setHyperparamA(e.target.value)}
                className="mt-1"
              />
            </div>

            <div>
              <label className="text-xs font-medium">Test Split Ratio</label>
              <Input type="number" step="0.05" min="0.1" max="0.5" value={testSize} onChange={(e) => setTestSize(Number(e.target.value))} className="mt-1" />
            </div>
            <div>
              <label className="text-xs font-medium">Random Seed</label>
              <Input type="number" value={randomState} onChange={(e) => setRandomState(Number(e.target.value))} className="mt-1" />
            </div>
            <div>
              <label className="text-xs font-medium">Numerical Scaler (Train-Only)</label>
              <Select value={scaler} onChange={(e) => setScaler(e.target.value)} className="mt-1">
                <option value="standard">StandardScaler</option>
                <option value="robust">RobustScaler</option>
                <option value="minmax">MinMaxScaler</option>
                <option value="none">None</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Numerical Imputer (Train-Only)</label>
              <Select value={numImputer} onChange={(e) => setNumImputer(e.target.value)} className="mt-1">
                <option value="median">Median</option>
                <option value="mean">Mean</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Categorical Encoder (Train-Only)</label>
              <Select value={encoder} onChange={(e) => setEncoder(e.target.value)} className="mt-1">
                <option value="onehot">OneHotEncoder</option>
                <option value="ordinal">OrdinalEncoder</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium">Categorical Imputer (Train-Only)</label>
              <Select value={catImputer} onChange={(e) => setCatImputer(e.target.value)} className="mt-1">
                <option value="most_frequent">Most Frequent</option>
                <option value="constant">Constant ('Missing')</option>
              </Select>
            </div>
            {taskType === "classification" && (
              <div>
                <label className="text-xs font-medium">Imbalance Strategy (Train-Only)</label>
                <Select value={resampling} onChange={(e) => setResampling(e.target.value)} className="mt-1">
                  <option value="none">None</option>
                  <option value="class_weight">Class Weighting (balanced)</option>
                  <option value="smote">SMOTE Oversampling</option>
                  <option value="random_oversample">Random Oversampling</option>
                  <option value="random_undersample">Random Undersampling</option>
                </Select>
              </div>
            )}
          </div>

          <div>
            <label className="text-xs font-medium">Input Features ({featureColumns.length} selected)</label>
            <div className="mt-2 flex flex-wrap gap-2">
              {columns
                .filter((c: any) => c.column !== targetColumn)
                .map((c: any) => (
                  <button
                    key={c.column}
                    type="button"
                    onClick={() => toggleFeature(c.column)}
                    className={`rounded-md border px-2.5 py-1 text-xs ${
                      featureColumns.includes(c.column)
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-background hover:bg-muted"
                    }`}
                  >
                    {c.column}
                  </button>
                ))}
            </div>
          </div>

          <div>
            <label className="text-xs font-medium">Also Compare Algorithms on Same Split</label>
            <div className="mt-2 flex flex-wrap gap-2">
              {availableModels
                .filter((m) => m.id !== modelName)
                .map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => toggleCompareModel(m.id)}
                    className={`rounded-md border px-2.5 py-1 text-xs ${
                      compareModels.includes(m.id)
                        ? "border-primary bg-primary/15 text-primary"
                        : "border-border bg-background hover:bg-muted"
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
            </div>
          </div>

          <Button onClick={handleTrain} disabled={training}>
            <Play className="h-4 w-4" />
            {training ? "Training Leakage-Safe Pipelines..." : "Run Experiment"}
          </Button>
        </CardContent>
      </Card>

      {/* Results */}
      {result && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Train / Test Split"
              value={`${result.split_info.train_rows} / ${result.split_info.test_rows}`}
              subtitle={`Seed ${result.split_info.random_state}${result.split_info.stratified ? " • Stratified" : ""}`}
            />
            {taskType === "classification" ? (
              <>
                <StatCard label="Test Accuracy" value={`${(result.user_pipeline.metrics.accuracy * 100).toFixed(2)}%`} subtitle={`Baseline: ${(result.baseline_pipeline.metrics.accuracy * 100).toFixed(2)}%`} />
                <StatCard label="Test F1-Score" value={result.user_pipeline.metrics.f1_score.toFixed(4)} subtitle={`Baseline: ${result.baseline_pipeline.metrics.f1_score.toFixed(4)}`} />
                <StatCard label="ROC-AUC" value={result.user_pipeline.metrics.roc_auc != null ? result.user_pipeline.metrics.roc_auc.toFixed(4) : "N/A"} subtitle={`Train time: ${result.user_pipeline.training_time_seconds}s`} />
              </>
            ) : (
              <>
                <StatCard label="Test R² Score" value={result.user_pipeline.metrics.r2.toFixed(4)} subtitle={`Baseline: ${result.baseline_pipeline.metrics.r2.toFixed(4)}`} />
                <StatCard label="Test RMSE" value={result.user_pipeline.metrics.rmse.toFixed(4)} subtitle={`Baseline: ${result.baseline_pipeline.metrics.rmse.toFixed(4)}`} />
                <StatCard label="Test MAE" value={result.user_pipeline.metrics.mae.toFixed(4)} subtitle={`Train time: ${result.user_pipeline.training_time_seconds}s`} />
              </>
            )}
          </div>

          {/* Baseline vs Configured Pipeline & Algorithm Comparison */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Baseline vs Configured Pipeline ({result.user_pipeline.model_label})</CardTitle>
                <CardDescription>Evaluated on identical held-out test records.</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-auto rounded-lg border border-border">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-muted">
                      <tr>
                        <th className="p-2.5">Metric</th>
                        <th className="p-2.5">Baseline (Median/OneHot, No Scaling)</th>
                        <th className="p-2.5">Your Configured Pipeline</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border font-mono">
                      {Object.keys(result.user_pipeline.metrics).map((k) => (
                        <tr key={k}>
                          <td className="p-2.5 font-sans font-medium uppercase">{k}</td>
                          <td className="p-2.5">{result.baseline_pipeline.metrics[k] ?? "N/A"}</td>
                          <td className="p-2.5 font-bold text-primary">{result.user_pipeline.metrics[k] ?? "N/A"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            {result.user_pipeline.confusion_matrix && (
              <Card>
                <CardHeader>
                  <CardTitle>Confusion Matrix (Held-Out Test Set)</CardTitle>
                </CardHeader>
                <CardContent>
                  <PlotlyChart
                    height={260}
                    data={[
                      {
                        type: "heatmap",
                        z: result.user_pipeline.confusion_matrix.matrix,
                        x: result.user_pipeline.confusion_matrix.labels.map((l: string) => `Pred: ${l}`),
                        y: result.user_pipeline.confusion_matrix.labels.map((l: string) => `True: ${l}`),
                        colorscale: "Blues",
                        text: result.user_pipeline.confusion_matrix.matrix,
                        texttemplate: "%{text}",
                      },
                    ]}
                    layout={{ margin: { t: 20, b: 60, l: 90, r: 20 } }}
                  />
                </CardContent>
              </Card>
            )}
          </div>

          {/* Multi-algorithm comparison */}
          <Card>
            <CardHeader>
              <CardTitle>Algorithm Comparison (Identical Split &amp; Preprocessing)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="overflow-auto rounded-lg border border-border">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted">
                    <tr>
                      <th className="p-2.5">Algorithm</th>
                      <th className="p-2.5">Train Time (s)</th>
                      {taskType === "classification" ? (
                        <>
                          <th className="p-2.5">Accuracy</th>
                          <th className="p-2.5">Precision</th>
                          <th className="p-2.5">Recall</th>
                          <th className="p-2.5">F1</th>
                          <th className="p-2.5">ROC-AUC</th>
                        </>
                      ) : (
                        <>
                          <th className="p-2.5">MAE</th>
                          <th className="p-2.5">MSE</th>
                          <th className="p-2.5">RMSE</th>
                          <th className="p-2.5">R²</th>
                        </>
                      )}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-mono">
                    {result.algorithm_comparisons.map((row: any) => (
                      <tr key={row.model_name}>
                        <td className="p-2.5 font-sans font-medium">{row.model_label}</td>
                        {row.error ? (
                          <td colSpan={6} className="p-2.5 text-destructive font-sans">{row.error}</td>
                        ) : (
                          <>
                            <td className="p-2.5">{row.training_time_seconds}</td>
                            {taskType === "classification" ? (
                              <>
                                <td className="p-2.5">{row.metrics.accuracy}</td>
                                <td className="p-2.5">{row.metrics.precision}</td>
                                <td className="p-2.5">{row.metrics.recall}</td>
                                <td className="p-2.5 font-bold">{row.metrics.f1_score}</td>
                                <td className="p-2.5">{row.metrics.roc_auc ?? "N/A"}</td>
                              </>
                            ) : (
                              <>
                                <td className="p-2.5">{row.metrics.mae}</td>
                                <td className="p-2.5">{row.metrics.mse}</td>
                                <td className="p-2.5">{row.metrics.rmse}</td>
                                <td className="p-2.5 font-bold">{row.metrics.r2}</td>
                              </>
                            )}
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          <CodeViewer
            code={result.python_pipeline_code.script}
            filename="leakage_safe_ml_pipeline.py"
            title="Reproducible Leakage-Safe ML Pipeline"
          />
        </div>
      )}
    </div>
  );
}
