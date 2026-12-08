import React, { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";
import { useApp } from "@/context/AppContext";

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  className?: string;
  height?: number;
}

export function PlotlyChart({ data, layout = {}, className = "", height = 320 }: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { theme } = useApp();

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const isDark = theme === "dark";
    const mergedLayout = {
      autosize: true,
      height,
      margin: { t: 36, r: 20, b: 48, l: 52, ...(layout.margin || {}) },
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: {
        color: isDark ? "#e2e8f0" : "#1e293b",
        family: "Inter, system-ui, sans-serif",
        size: 12,
      },
      xaxis: {
        gridcolor: isDark ? "rgba(148,163,184,0.15)" : "rgba(15,23,42,0.08)",
        zerolinecolor: isDark ? "rgba(148,163,184,0.2)" : "rgba(15,23,42,0.12)",
        ...(layout.xaxis || {}),
      },
      yaxis: {
        gridcolor: isDark ? "rgba(148,163,184,0.15)" : "rgba(15,23,42,0.08)",
        zerolinecolor: isDark ? "rgba(148,163,184,0.2)" : "rgba(15,23,42,0.12)",
        ...(layout.yaxis || {}),
      },
      ...layout,
    };

    Plotly.react(el, data, mergedLayout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
    });

    const handleResize = () => {
      if (el) Plotly.Plots.resize(el);
    };
    window.addEventListener("resize", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
    };
  }, [data, layout, height, theme]);

  return <div ref={containerRef} className={`w-full ${className}`} style={{ minHeight: height }} />;
}
