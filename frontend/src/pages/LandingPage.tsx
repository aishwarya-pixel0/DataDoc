import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  Code2,
  Database,
  FileSpreadsheet,
  FlaskConical,
  Moon,
  ShieldCheck,
  Sliders,
  Sparkles,
  Sun,
} from "lucide-react";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { datasetApi, extractErrorMessage } from "@/services/api";

export function LandingPage() {
  const navigate = useNavigate();
  const { theme, toggleTheme, setSession, addToast } = useApp();
  const [loadingDemo, setLoadingDemo] = useState<string | null>(null);

  const handleTryDemo = async (demoId = "student_performance") => {
    setLoadingDemo(demoId);
    try {
      const res = await datasetApi.loadDemo(demoId);
      setSession(res.session);
      addToast({
        title: `Loaded ${res.session.filename}`,
        description: `${res.session.rows} rows × ${res.session.columns} columns ready for diagnosis.`,
        variant: "success",
      });
      navigate("/app/overview");
    } catch (err) {
      addToast({
        title: "Could not load demo dataset",
        description: extractErrorMessage(err),
        variant: "error",
      });
    } finally {
      setLoadingDemo(null);
    }
  };

  const features = [
    {
      icon: BarChart3,
      title: "Statistical Profiling Engine",
      desc: "Automatic dataset-level and column-level statistics, distributions, skewness, kurtosis, and Plotly visualizations.",
    },
    {
      icon: ShieldCheck,
      title: "Transparent Quality Scoring",
      desc: "Completeness, Uniqueness, Consistency, and rule-based Validity scored honestly with configurable weights.",
    },
    {
      icon: Sparkles,
      title: "Explainable Recommendations",
      desc: "Evidence-backed preprocessing advice with reasoning, alternatives, limitations, and one-click preview.",
    },
    {
      icon: Sliders,
      title: "Interactive Preprocessing & Undo",
      desc: "Scale, encode, impute, deduplicate, winsorize, and filter with full undo/redo and version comparison.",
    },
    {
      icon: Code2,
      title: "Automatic Python Codegen",
      desc: "Every applied transformation compiles into a clean, reproducible Pandas & Scikit-learn script.",
    },
    {
      icon: FlaskConical,
      title: "Leakage-Safe ML Playground",
      desc: "Train and compare classifiers and regressors using strict train-only pipelines and held-out evaluation.",
    },
  ];

  const workflow = [
    { step: "01", title: "Upload or Load Demo", desc: "Import CSV/XLSX with delimiter & sheet detection" },
    { step: "02", title: "Diagnose & Profile", desc: "Inspect distributions, missingness, outliers & correlations" },
    { step: "03", title: "Clean & Transform", desc: "Preview & apply reversible operations with Python code" },
    { step: "04", title: "Experiment & Export", desc: "Run leakage-safe ML pipelines & export PDF/CSV/scripts" },
  ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Top Navbar */}
      <header className="border-b border-border bg-card/80 backdrop-blur sticky top-0 z-30">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-bold tracking-tight">DataDoctor</span>
              <span className="hidden sm:inline ml-2 text-xs text-muted-foreground">
                Quality & Preprocessing Platform
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => navigate("/app/learning")}>
              <BookOpen className="h-4 w-4" />
              Learning Hub
            </Button>
            <Button variant="outline" size="icon" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <Button size="sm" onClick={() => navigate("/app/upload")}>
              Get Started
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
        <div className="mx-auto max-w-3xl text-center">
          <Badge variant="default" className="mb-4 px-3 py-1 text-xs">
            Local Statistical Engine • Zero Paid APIs • Leakage-Safe ML
          </Badge>
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            DataDoctor
          </h1>
          <p className="mt-3 text-xl font-semibold text-primary">
            Diagnose. Clean. Transform. Learn.
          </p>
          <p className="mt-5 text-base leading-relaxed text-muted-foreground sm:text-lg">
            An intelligent dataset quality analysis and preprocessing platform built for students,
            data analysts, and ML practitioners. Understand why data quality issues happen, preview
            every transformation safely, generate reproducible Python pipelines, and evaluate models
            without data leakage.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Button size="lg" onClick={() => navigate("/app/upload")}>
              Get Started
              <ArrowRight className="h-4 w-4" />
            </Button>
            <Button
              size="lg"
              variant="outline"
              disabled={loadingDemo !== null}
              onClick={() => handleTryDemo("student_performance")}
            >
              <Database className="h-4 w-4" />
              {loadingDemo === "student_performance" ? "Loading Demo..." : "Try Demo Dataset"}
            </Button>
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-4 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1.5">
              <FileSpreadsheet className="h-3.5 w-3.5 text-primary" />
              Supported formats: <strong>CSV</strong> (auto delimiter/encoding) & <strong>XLSX</strong> (multi-sheet)
            </span>
          </div>
        </div>

        {/* Bundled Demo Quick Cards */}
        <div className="mt-12 grid gap-4 md:grid-cols-2">
          <Card className="border-primary/25 bg-card">
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle>Demo 1: Student Performance Dataset</CardTitle>
                <Badge variant="secondary">255 rows × 13 cols</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-xs text-muted-foreground">
              <p>
                Contains missing study hours & attendance, extreme age outliers (-2, 94), 5 exact duplicates,
                inconsistent department casing (<code>&quot;computer science&quot;</code>, <code>&quot;CS&quot;</code>),
                a constant column, and collinear scores.
              </p>
              <Button
                size="sm"
                variant="secondary"
                disabled={loadingDemo !== null}
                onClick={() => handleTryDemo("student_performance")}
              >
                {loadingDemo === "student_performance" ? "Loading..." : "Explore Student Dataset"}
              </Button>
            </CardContent>
          </Card>

          <Card className="border-primary/25 bg-card">
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle>Demo 2: Loan Approval Classification</CardTitle>
                <Badge variant="warning">Imbalanced (~4.5:1)</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-xs text-muted-foreground">
              <p>
                Binary classification dataset (~82% Approved / ~18% Rejected) with skewed income,
                extreme outliers, missing credit scores, duplicates, and redundant income features—ideal
                for SMOTE & class weighting experiments.
              </p>
              <Button
                size="sm"
                variant="secondary"
                disabled={loadingDemo !== null}
                onClick={() => handleTryDemo("loan_approval")}
              >
                {loadingDemo === "loan_approval" ? "Loading..." : "Explore Loan Dataset"}
              </Button>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* Problems Addressed & Features */}
      <section className="border-t border-border bg-muted/30 py-14">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight">Problems DataDoctor Solves</h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Real-world datasets arrive with silent quality defects—hidden missingness, casing
              mismatches, multicollinearity, class imbalance, and preprocessing leakage that invalidate
              model evaluation. DataDoctor turns opaque data cleaning into a guided, auditable workflow.
            </p>
          </div>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((f) => {
              const Icon = f.icon;
              return (
                <Card key={f.title}>
                  <CardContent className="p-5">
                    <div className="mb-3 inline-flex rounded-lg bg-primary/10 p-2.5 text-primary">
                      <Icon className="h-5 w-5" />
                    </div>
                    <h3 className="text-sm font-semibold">{f.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{f.desc}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* Workflow */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <h2 className="text-2xl font-bold tracking-tight text-center">Dataset Processing Workflow</h2>
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {workflow.map((w) => (
            <div key={w.step} className="rounded-xl border border-border bg-card p-5">
              <div className="font-mono text-xs font-bold text-primary">STEP {w.step}</div>
              <h3 className="mt-2 text-sm font-semibold">{w.title}</h3>
              <p className="mt-1 text-xs text-muted-foreground">{w.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
