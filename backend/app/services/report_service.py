from __future__ import annotations

import io
import json
import os
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "datadoctor_mpl"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.code_generator import generate_preprocessing_script
from app.services.dataset_service import DatasetSession, dataset_service
from app.services.duplicate_service import analyze_duplicates
from app.services.missing_value_service import analyze_missing_values
from app.services.profiling_service import profile_dataset
from app.services.quality_service import evaluate_data_quality
from app.services.recommendation_engine import generate_recommendations
from app.utils.serialization import (
    safe_filename,
    sanitize_dataframe_for_csv_export,
    sanitize_for_json,
)


def export_cleaned_csv(session: DatasetSession) -> tuple[bytes, str]:
    safe_df = sanitize_dataframe_for_csv_export(session.working_df)
    csv_bytes = safe_df.to_csv(index=False).encode("utf-8")
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return csv_bytes, f"cleaned_{stem}.csv"


def export_cleaned_excel(session: DatasetSession) -> tuple[bytes, str]:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        session.working_df.to_excel(writer, index=False, sheet_name="Cleaned_Data")
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return buf.getvalue(), f"cleaned_{stem}.xlsx"


def build_comprehensive_summary(session: DatasetSession) -> Dict[str, Any]:
    orig_df = session.history.load_original()
    orig_quality = session.original_quality_snapshot or evaluate_data_quality(
        orig_df, validation_rules=session.validation_rules
    )
    curr_profile = profile_dataset(session.working_df)
    curr_quality = evaluate_data_quality(
        session.working_df, validation_rules=session.validation_rules
    )
    comparison = dataset_service.compare_with_original(session.session_id)
    missing = analyze_missing_values(session.working_df)
    duplicates = analyze_duplicates(session.working_df)
    recommendations = generate_recommendations(
        session.working_df,
        dismissed_ids=session.dismissed_recommendations,
        applied_ids=session.applied_recommendations,
    )
    script_bundle = generate_preprocessing_script(session)

    return sanitize_for_json(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "session": session.to_info().model_dump(mode="json"),
            "original_quality": orig_quality,
            "current_quality": curr_quality,
            "current_profile": curr_profile,
            "before_after_comparison": comparison,
            "missing_analysis": missing["summary"],
            "duplicate_analysis": duplicates["summary"],
            "recommendations": recommendations["recommendations"],
            "transformation_history": session.history.get_timeline(),
            "python_script": script_bundle["script"],
            "ml_experiments": session.ml_experiments,
        }
    )


def _render_quality_chart(orig_q: Dict[str, Any], curr_q: Dict[str, Any]) -> io.BytesIO:
    dims = [d["name"] for d in orig_q["dimensions"] if d["score"] is not None]
    orig_scores = [d["score"] for d in orig_q["dimensions"] if d["score"] is not None]
    curr_map = {d["name"]: d["score"] for d in curr_q["dimensions"]}
    curr_scores = [curr_map.get(name, 0) or 0 for name in dims]

    fig, ax = plt.subplots(figsize=(6.2, 2.8), dpi=140)
    x = range(len(dims))
    width = 0.35
    ax.bar([i - width / 2 for i in x], orig_scores, width, label="Original", color="#94a3b8")
    ax.bar([i + width / 2 for i in x], curr_scores, width, label="Current", color="#2563eb")
    ax.set_ylim(0, 108)
    ax.set_ylabel("Score (0–100)")
    ax.set_title("Quality Dimensions: Original vs Current")
    ax.set_xticks(list(x))
    ax.set_xticklabels(dims)
    ax.legend(frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _render_missing_chart(missing_dist: List[Dict[str, Any]]) -> io.BytesIO | None:
    top_missing = [m for m in missing_dist if m["missing_count"] > 0][:8]
    if not top_missing:
        return None
    cols = [m["column"][:18] for m in top_missing]
    pcts = [m["missing_pct"] for m in top_missing]

    fig, ax = plt.subplots(figsize=(6.2, 2.6), dpi=140)
    ax.barh(cols[::-1], pcts[::-1], color="#f59e0b")
    ax.set_xlabel("Missing Values (%)")
    ax.set_title("Top Columns by Missingness")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_pdf_report(session: DatasetSession) -> tuple[bytes, str]:
    """Build a multi-section PDF report containing overview, quality, issues, transforms, charts, and ML results."""
    summary_data = build_comprehensive_summary(session)
    orig_q = summary_data["original_quality"]
    curr_q = summary_data["current_quality"]
    comp = summary_data["before_after_comparison"]
    profile_sum = summary_data["current_profile"]["summary"]
    timeline = summary_data["transformation_history"]
    recs = summary_data["recommendations"]
    ml_exps = summary_data["ml_experiments"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("DDH1", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1e3a8a"), spaceAfter=6)
    h2 = ParagraphStyle("DDH2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#1d4ed8"), spaceBefore=12, spaceAfter=4)
    body = ParagraphStyle("DDBody", parent=styles["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("DDSmall", parent=styles["BodyText"], fontSize=8.5, leading=11, textColor=colors.HexColor("#475569"))

    story: List[Any] = []
    story.append(Paragraph("DataDoctor — Dataset Quality & Preprocessing Report", h1))
    story.append(
        Paragraph(
            f"<b>Dataset:</b> {session.filename} &nbsp;|&nbsp; <b>Session ID:</b> {session.session_id} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {summary_data['generated_at'][:19]} UTC",
            small,
        )
    )
    story.append(Spacer(1, 10))

    # 1. Dataset Overview & Before-After Comparison
    story.append(Paragraph("1. Dataset Overview & Before-and-After Comparison", h2))
    overview_table = Table(
        [
            ["Metric", "Original Dataset", "Current Dataset"],
            ["Rows", str(comp["original_shape"]["rows"]), str(comp["current_shape"]["rows"])],
            ["Columns", str(comp["original_shape"]["columns"]), str(comp["current_shape"]["columns"])],
            ["Missing Cells", str(comp["missing_before"]), str(comp["missing_after"])],
            ["Exact Duplicate Rows", str(comp["duplicates_before"]), str(comp["duplicates_after"])],
            ["Heuristic Quality Score", f"{orig_q['overall_score']:.1f} / 100", f"{curr_q['overall_score']:.1f} / 100"],
        ],
        colWidths=[2.3 * inch, 2.2 * inch, 2.2 * inch],
    )
    overview_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eff6ff")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(overview_table)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"Current schema breakdown: {profile_sum['numerical_count']} numerical, "
            f"{profile_sum['categorical_count']} categorical, {profile_sum['boolean_count']} boolean, "
            f"{profile_sum['datetime_count']} datetime column(s). Memory footprint: {profile_sum['memory_usage_mb']} MB.",
            body,
        )
    )

    # 2. Quality Assessment & Visualizations
    story.append(Paragraph("2. Data Quality Assessment", h2))
    story.append(Paragraph(f"<i>{curr_q['disclaimer']}</i>", small))
    story.append(Spacer(1, 6))
    q_chart = _render_quality_chart(orig_q, curr_q)
    story.append(RLImage(q_chart, width=5.8 * inch, height=2.6 * inch))

    m_chart = _render_missing_chart(summary_data["current_profile"]["missing_distribution"])
    if m_chart is not None:
        story.append(Spacer(1, 6))
        story.append(RLImage(m_chart, width=5.8 * inch, height=2.4 * inch))

    # 3. Detected Issues
    story.append(Paragraph("3. Detected Quality Issues (Current State)", h2))
    issues = curr_q.get("issues", [])
    if not issues:
        story.append(Paragraph("No structural completeness, uniqueness, consistency, or rule issues detected.", body))
    else:
        for iss in issues[:12]:
            story.append(
                Paragraph(
                    f"• <b>[{iss['severity'].upper()}] {iss['dimension']}</b>"
                    + (f" ({iss['column']})" if iss.get("column") else "")
                    + f": {iss['description']}",
                    body,
                )
            )

    # 4. Recommendations
    story.append(Paragraph("4. Explainable Recommendations", h2))
    if not recs:
        story.append(Paragraph("No active preprocessing recommendations.", body))
    else:
        for rec in recs[:10]:
            story.append(
                Paragraph(
                    f"• <b>[{rec['status'].upper()} / {rec['severity'].upper()}]</b> {rec['recommended_action']} — "
                    f"{rec['evidence']}",
                    body,
                )
            )

    # 5. Applied Transformations
    story.append(Paragraph("5. Applied Transformations Timeline", h2))
    if not timeline:
        story.append(Paragraph("No transformations have been applied in this session yet.", body))
    else:
        for idx, step in enumerate(timeline, start=1):
            story.append(
                Paragraph(
                    f"{idx}. <b>{step['operation_type']}</b> — {step['description']} "
                    f"(Rows: {step['row_count_before']} → {step['row_count_after']})",
                    body,
                )
            )

    # 6. ML Evaluation Results
    story.append(Paragraph("6. Machine Learning Experimentation Results", h2))
    if not ml_exps:
        story.append(Paragraph("No ML experiments have been executed in this session yet.", body))
    else:
        latest = ml_exps[-1]
        up = latest["user_pipeline"]
        bp = latest["baseline_pipeline"]
        story.append(
            Paragraph(
                f"Latest experiment: <b>{latest['task_type'].title()}</b> predicting <b>{latest['target_column']}</b> "
                f"using <b>{up['model_label']}</b> (Train rows: {latest['split_info']['train_rows']}, "
                f"Test rows: {latest['split_info']['test_rows']}, Seed: {latest['split_info']['random_state']}).",
                body,
            )
        )
        metrics_keys = list(up["metrics"].keys())
        ml_rows = [["Metric", "Baseline Pipeline", "Configured Pipeline"]]
        for mk in metrics_keys:
            ml_rows.append([mk.upper(), str(bp["metrics"].get(mk)), str(up["metrics"].get(mk))])
        ml_table = Table(ml_rows, colWidths=[2.3 * inch, 2.2 * inch, 2.2 * inch])
        ml_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eff6ff")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(Spacer(1, 4))
        story.append(ml_table)

    # 7. Methodology & Limitations
    story.append(Paragraph("7. Methodology & Limitations", h2))
    story.append(
        Paragraph(
            "• Statistical profiling, outlier detection (IQR, Z-score, Isolation Forest), and rule-based "
            "recommendations run deterministically on local session data without external LLM calls.<br/>"
            "• The Data Quality Score is a heuristic structural indicator and does not guarantee downstream model accuracy.<br/>"
            "• All ML Playground pipelines split train/test data prior to fitting imputers, scalers, encoders, and resamplers.",
            small,
        )
    )

    doc.build(story)
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return buf.getvalue(), f"datadoctor_report_{stem}.pdf"
