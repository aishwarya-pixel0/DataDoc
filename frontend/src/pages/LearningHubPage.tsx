import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, BookOpen } from "lucide-react";
import { CodeViewer } from "@/components/common/CodeViewer";
import { PlotlyChart } from "@/components/common/PlotlyChart";
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from "@/components/ui/primitives";
import { LEARNING_TOPICS } from "@/data/learningTopics";

export function LearningHubPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialTopic = searchParams.get("topic") || LEARNING_TOPICS[0].id;
  const [activeId, setActiveId] = useState(initialTopic);
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [outlierDemoVal, setOutlierDemoVal] = useState(180);

  useEffect(() => {
    const q = searchParams.get("topic");
    if (q && LEARNING_TOPICS.some((t) => t.id === q)) {
      setActiveId(q);
    }
  }, [searchParams]);

  const filteredTopics = useMemo(
    () =>
      categoryFilter === "All"
        ? LEARNING_TOPICS
        : LEARNING_TOPICS.filter((t) => t.category === categoryFilter),
    [categoryFilter]
  );

  const topic = LEARNING_TOPICS.find((t) => t.id === activeId) || LEARNING_TOPICS[0];

  const renderInteractiveChart = () => {
    if (topic.chartKind === "central_tendency" || topic.chartKind === "iqr") {
      const vals = [55, 62, 65, 68, 70, 72, 74, 78, outlierDemoVal];
      const mean = vals.reduce((a, b) => a + b, 0) / vals.length;
      const sorted = [...vals].sort((a, b) => a - b);
      const median = sorted[Math.floor(sorted.length / 2)];
      return (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <label className="font-medium">
              Adjust Extreme Observation Value: <strong>{outlierDemoVal}</strong>
            </label>
            <input
              type="range"
              min={70}
              max={350}
              value={outlierDemoVal}
              onChange={(e) => setOutlierDemoVal(Number(e.target.value))}
              className="w-48"
            />
            <span className="font-mono">Mean = {mean.toFixed(1)} | Median = {median.toFixed(1)}</span>
          </div>
          <PlotlyChart
            height={250}
            data={[
              { type: "box", x: vals, name: "Distribution", boxpoints: "all", jitter: 0.3, marker: { color: "#2563eb" } },
            ]}
            layout={{ title: "Interactive Mean vs Median Sensitivity" }}
          />
        </div>
      );
    }

    if (topic.chartKind === "skewness") {
      const rightSkewed = [12, 14, 15, 16, 17, 18, 19, 21, 24, 28, 35, 48, 72, 110];
      return (
        <PlotlyChart
          height={240}
          data={[{ type: "histogram", x: rightSkewed, nbinsx: 8, marker: { color: "#f59e0b" } }]}
          layout={{ title: "Right-Skewed Distribution (Long Positive Tail)" }}
        />
      );
    }

    if (topic.chartKind === "overfitting") {
      const depths = [1, 2, 3, 4, 5, 6, 8, 10, 12];
      const trainAcc = [0.68, 0.76, 0.82, 0.86, 0.90, 0.94, 0.97, 0.99, 1.0];
      const testAcc = [0.67, 0.75, 0.81, 0.84, 0.85, 0.83, 0.79, 0.75, 0.72];
      return (
        <PlotlyChart
          height={260}
          data={[
            { type: "scatter", mode: "lines+markers", name: "Train Accuracy", x: depths, y: trainAcc, line: { color: "#2563eb" } },
            { type: "scatter", mode: "lines+markers", name: "Held-Out Test Accuracy", x: depths, y: testAcc, line: { color: "#10b981" } },
          ]}
          layout={{
            title: "Bias-Variance Trade-off vs Tree Depth",
            xaxis: { title: "Model Complexity (max_depth)" },
            yaxis: { title: "Accuracy" },
          }}
        />
      );
    }

    if (topic.chartKind === "imbalance") {
      return (
        <PlotlyChart
          height={240}
          data={[
            {
              type: "bar",
              x: ["Before SMOTE (Train)", "After SMOTE (Train Only)", "Held-Out Test (Untouched)"],
              y: [18, 82, 18],
              name: "Minority Class",
              marker: { color: "#f59e0b" },
            },
            {
              type: "bar",
              x: ["Before SMOTE (Train)", "After SMOTE (Train Only)", "Held-Out Test (Untouched)"],
              y: [82, 82, 82],
              name: "Majority Class",
              marker: { color: "#2563eb" },
            },
          ]}
          layout={{ barmode: "group", title: "Leakage-Safe Training-Only Resampling" }}
        />
      );
    }

    return (
      <PlotlyChart
        height={240}
        data={[
          {
            type: "scatter",
            mode: "markers",
            x: [1, 2, 3, 4, 5, 6, 7, 8],
            y: [2.1, 4.0, 5.8, 8.2, 10.1, 11.7, 14.2, 16.0],
            marker: { color: "#2563eb", size: 9 },
          },
        ]}
        layout={{ title: "Illustrative Feature Relationship (r ≈ 0.99)" }}
      />
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <BookOpen className="h-6 w-6 text-primary" />
          Data Science & ML Learning Hub
        </h1>
        <p className="text-sm text-muted-foreground">
          Interactive reference covering every statistical formula, preprocessing transformation, and ML principle used in DataDoctor.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Topic Sidebar */}
        <Card className="lg:col-span-4 h-fit">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Topics ({LEARNING_TOPICS.length})</CardTitle>
            <div className="flex flex-wrap gap-1.5 pt-2">
              {["All", "Statistics", "Data Quality", "Preprocessing", "Machine Learning"].map((cat) => (
                <button
                  key={cat}
                  onClick={() => setCategoryFilter(cat)}
                  className={`rounded-full px-2.5 py-0.5 text-[11px] border ${
                    categoryFilter === cat
                      ? "bg-primary text-primary-foreground border-primary"
                      : "border-border hover:bg-muted"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="space-y-1 max-h-[560px] overflow-y-auto">
            {filteredTopics.map((t) => (
              <button
                key={t.id}
                onClick={() => {
                  setActiveId(t.id);
                  setSearchParams({ topic: t.id });
                }}
                className={`w-full text-left rounded-lg px-3 py-2 text-xs transition-colors ${
                  t.id === topic.id
                    ? "bg-primary text-primary-foreground font-medium"
                    : "hover:bg-muted text-foreground"
                }`}
              >
                <div>{t.title}</div>
                <div className={`text-[10px] ${t.id === topic.id ? "text-primary-foreground/80" : "text-muted-foreground"}`}>
                  {t.category}
                </div>
              </button>
            ))}
          </CardContent>
        </Card>

        {/* Topic Detail */}
        <div className="lg:col-span-8 space-y-5">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Badge variant="default">{topic.category}</Badge>
                <Button size="sm" variant="outline" onClick={() => navigate(topic.usedInDataDoctor.path)}>
                  Open in {topic.usedInDataDoctor.module}
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </div>
              <CardTitle className="text-xl pt-2">{topic.title}</CardTitle>
              <CardDescription className="text-sm text-foreground/90 pt-1">
                {topic.definition}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 text-xs">
              <div className="rounded-lg border border-border bg-muted/40 p-3.5">
                <div className="font-semibold text-foreground mb-1">Mathematical Formula</div>
                <div className="font-mono text-sm text-primary">{topic.formula}</div>
              </div>

              <div className="rounded-lg border border-border p-3.5">
                <div className="font-semibold text-foreground mb-1">Worked Example</div>
                <p className="text-muted-foreground leading-relaxed">{topic.workedExample}</p>
              </div>

              <div>
                <div className="font-semibold text-foreground mb-2">Interactive Visualization</div>
                {renderInteractiveChart()}
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3.5">
                  <div className="font-semibold text-emerald-700 dark:text-emerald-300 mb-1">Advantages</div>
                  <ul className="list-disc pl-4 space-y-1 text-muted-foreground">
                    {topic.advantages.map((a, i) => <li key={i}>{a}</li>)}
                  </ul>
                </div>
                <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3.5">
                  <div className="font-semibold text-amber-700 dark:text-amber-300 mb-1">Limitations</div>
                  <ul className="list-disc pl-4 space-y-1 text-muted-foreground">
                    {topic.limitations.map((l, i) => <li key={i}>{l}</li>)}
                  </ul>
                </div>
              </div>

              <div className="rounded-lg border border-primary/30 bg-primary/5 p-3.5">
                <div className="font-semibold text-foreground mb-1">
                  Where Used in DataDoctor ({topic.usedInDataDoctor.module})
                </div>
                <p className="text-muted-foreground">{topic.usedInDataDoctor.how}</p>
              </div>

              <CodeViewer code={topic.pythonCode} filename={`${topic.id}.py`} title="Python Implementation" />
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
