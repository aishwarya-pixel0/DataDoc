import React from "react";
import { Code2, Download, FileJson, FileSpreadsheet, FileText } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { useApp } from "@/context/AppContext";
import { reportsApi } from "@/services/api";

export function ReportsPage() {
  const { session } = useApp();

  if (!session) return <EmptyState />;

  const exportsList = [
    {
      kind: "pdf",
      title: "Comprehensive PDF Report",
      desc: "Executive report with overview, original vs current quality, charts, issues, recommendations, transformations, ML metrics, and methodology.",
      icon: FileText,
      primary: true,
    },
    {
      kind: "csv",
      title: "Cleaned Dataset (.csv)",
      desc: "Formula-injection sanitized CSV export of your current working dataset.",
      icon: FileSpreadsheet,
    },
    {
      kind: "excel",
      title: "Cleaned Dataset (.xlsx)",
      desc: "Excel workbook export of your cleaned dataset.",
      icon: FileSpreadsheet,
    },
    {
      kind: "python",
      title: "Python Preprocessing Script (.py)",
      desc: "Executable Pandas/Scikit-learn script reproducing every applied transformation.",
      icon: Code2,
    },
    {
      kind: "summary",
      title: "Complete JSON Analysis Summary",
      desc: "Full machine-readable bundle of profiling, quality, recommendations, history, and ML experiments.",
      icon: FileJson,
    },
    {
      kind: "profiling",
      title: "Dataset Profiling Report (.json)",
      desc: "Detailed dataset-level and column-level statistical summary.",
      icon: FileJson,
    },
    {
      kind: "quality",
      title: "Data Quality Report (.json)",
      desc: "Dimension scores, weights, custom rules, and detected issues.",
      icon: FileJson,
    },
    {
      kind: "history",
      title: "Preprocessing History (.json)",
      desc: "Auditable timeline of operations, parameters, and affected record counts.",
      icon: FileJson,
    },
    {
      kind: "ml",
      title: "ML Evaluation Report (.json)",
      desc: "Metrics, splits, confusion matrices, and comparisons from ML Playground runs.",
      icon: FileJson,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Reports & Exports</h1>
        <p className="text-sm text-muted-foreground">
          Download cleaned datasets, reproducible Python pipelines, JSON reports, and publication-ready PDF summaries.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {exportsList.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.kind} className={item.primary ? "border-primary/50" : ""}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="rounded-lg bg-primary/10 p-2 text-primary">
                    <Icon className="h-4 w-4" />
                  </div>
                  <CardTitle className="text-sm">{item.title}</CardTitle>
                </div>
                <CardDescription className="pt-1">{item.desc}</CardDescription>
              </CardHeader>
              <CardContent>
                <a href={reportsApi.exportUrl(session.session_id, item.kind)} download>
                  <Button variant={item.primary ? "default" : "outline"} size="sm" className="w-full">
                    <Download className="h-4 w-4" />
                    Download
                  </Button>
                </a>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
