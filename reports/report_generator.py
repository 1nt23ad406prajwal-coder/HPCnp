import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


PROJECT_TITLE = "HPC-Enabled Disease Risk Prediction Using Blood Test Parameters for Diabetes"
APP_NAME = "GlucoHPC AI Clinical Decision-Support Prototype"


def _build_shap_chart(contributions: list[Dict[str, Any]]) -> Optional[Drawing]:
    top = contributions[:8]
    if not top:
        return None
    drawing = Drawing(460, 160)
    chart = HorizontalBarChart()
    chart.x = 140
    chart.y = 20
    chart.height = 120
    chart.width = 290
    vals = [float(c["contribution"]) for c in top]
    chart.data = [vals]
    chart.categoryAxis.categoryNames = [str(c["feature"])[:22] for c in top]
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.labels.fontSize = 8
    min_v = min(vals)
    max_v = max(vals)
    span = max(abs(min_v), abs(max_v), 0.05)
    chart.valueAxis.valueMin = -span * 1.15
    chart.valueAxis.valueMax = span * 1.15
    chart.bars[0].fillColor = colors.HexColor("#1d4ed8")
    drawing.add(String(10, 145, "Top Feature Contributions (SHAP / Attribution)", fontSize=9, fillColor=colors.HexColor("#0f172a")))
    drawing.add(chart)
    return drawing


def generate_prediction_pdf(
    prediction_data: Dict[str, Any],
    patient_data: Dict[str, Any],
    lab_report_data: Optional[Dict[str, Any]] = None,
    output_path: Optional[str | Path] = None,
) -> bytes:
    """
    Generate a professional PDF report using ReportLab containing patient ID,
    test parameters, model prediction, version, timestamp, XAI explanation, and
    mandatory medical disclaimer.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=22 * mm,
        bottomMargin=22 * mm,
        title=f"Prediction Report {prediction_data.get('prediction_uid', '')}",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0f172a")
    blue = colors.HexColor("#1d4ed8")
    light_blue = colors.HexColor("#eff6ff")
    border = colors.HexColor("#cbd5e1")
    warn_bg = colors.HexColor("#fef2f2")
    warn_border = colors.HexColor("#dc2626")

    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, textColor=navy, spaceAfter=4)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11, textColor=blue, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, textColor=navy, leading=13)
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), leading=11)

    generated_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    def _header_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFillColor(navy)
        canvas.rect(0, A4[1] - 14 * mm, A4[0], 14 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(18 * mm, A4[1] - 9 * mm, APP_NAME)
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 9 * mm, f"Report Generated: {generated_ts}")

        canvas.setStrokeColor(border)
        canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(
            18 * mm,
            9 * mm,
            "Educational AI Decision-Support Prototype — Not a Medical Diagnosis.",
        )
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    story = []
    story.append(Paragraph(PROJECT_TITLE, h1))
    story.append(Paragraph(f"<b>Application:</b> {APP_NAME}", small))
    story.append(Spacer(1, 6))

    # Patient & Prediction Metadata Table
    story.append(Paragraph("Patient & Prediction Summary", h2))
    test_date = (
        lab_report_data.get("test_date")
        if lab_report_data and lab_report_data.get("test_date")
        else prediction_data.get("created_at", "N/A")
    )
    prob_str = (
        f"{round(prediction_data['probability'] * 100, 2)}% (Calibrated)"
        if prediction_data.get("probability") is not None and prediction_data.get("is_calibrated")
        else "Not calibrated / Class output only"
    )
    summary_rows = [
        ["Patient Record ID", str(patient_data.get("patient_uid", "N/A")), "Patient Name", str(patient_data.get("full_name", "N/A"))],
        ["Prediction ID", str(prediction_data.get("prediction_uid", "N/A")), "Test Date", str(test_date)[:19]],
        ["Model Name", str(prediction_data.get("model_name", "N/A")), "Model Version", str(prediction_data.get("model_version", "N/A"))],
        ["Predicted Class", str(prediction_data.get("predicted_class", "N/A")), "Estimated Risk Category", str(prediction_data.get("risk_category", "N/A"))],
        ["Model Probability", prob_str, "Prediction Timestamp", str(prediction_data.get("created_at", ""))[:19]],
    ]
    t_sum = Table(summary_rows, colWidths=[34 * mm, 52 * mm, 38 * mm, 50 * mm])
    t_sum.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_blue),
                ("BACKGROUND", (2, 0), (2, -1), light_blue),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_sum)

    # Input Test Parameters Table
    story.append(Paragraph("Laboratory & Input Test Parameters", h2))
    params = prediction_data.get("input_parameters") or {}
    param_rows = [["Parameter", "Measured Value"]]
    for k, v in params.items():
        param_rows.append([str(k), str(v)])
    t_par = Table(param_rows, colWidths=[95 * mm, 79 * mm])
    t_par.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_blue]),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t_par)

    # Explainable AI Section
    explanation = prediction_data.get("explanation")
    if explanation and explanation.get("contributions"):
        story.append(Paragraph("Explainable AI (Feature Contribution Analysis)", h2))
        story.append(
            Paragraph(
                f"<b>Method:</b> {explanation.get('method', 'N/A')} | "
                f"<b>Base Value:</b> {explanation.get('base_value', 'N/A')}",
                body,
            )
        )
        story.append(Spacer(1, 4))
        chart = _build_shap_chart(explanation["contributions"])
        if chart:
            story.append(chart)
            story.append(Spacer(1, 4))

        exp_rows = [["Feature", "Input Value", "Contribution", "Direction"]]
        for item in explanation["contributions"][:10]:
            exp_rows.append(
                [
                    str(item["feature"]),
                    str(item.get("input_value", "")),
                    str(item["contribution"]),
                    "Increases Risk Score" if item["direction"] == "positive" else "Decreases Risk Score",
                ]
            )
        t_exp = Table(exp_rows, colWidths=[56 * mm, 34 * mm, 34 * mm, 50 * mm])
        t_exp.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), blue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t_exp)
        if explanation.get("disclaimer"):
            story.append(Spacer(1, 4))
            story.append(Paragraph(explanation["disclaimer"], small))

    # Post-Prediction Educational Suggestions
    suggestions = prediction_data.get("suggestions") or []
    if suggestions:
        story.append(Paragraph("Educational Recommendations & Next Steps", h2))
        for sug in suggestions:
            story.append(
                Paragraph(
                    f"<b>[{sug.get('category', 'Guidance')}] {sug.get('title', '')}:</b> "
                    f"{sug.get('detail', '')}",
                    body,
                )
            )
            story.append(Spacer(1, 3))

    # Doctor Referral / Consultation Notes
    esc_status = prediction_data.get("escalation_status")
    if esc_status in ("pending_doctor_review", "reviewed"):
        story.append(Paragraph("Doctor Consultation & Referral Status", h2))
        doc_name = prediction_data.get("escalated_doctor_name") or "Assigned Physician"
        doc_dept = prediction_data.get("escalated_doctor_department") or ""
        story.append(
            Paragraph(
                f"<b>Status:</b> {esc_status.replace('_', ' ').title()} | "
                f"<b>Referred To:</b> {doc_name} ({doc_dept})",
                body,
            )
        )
        if prediction_data.get("doctor_notes"):
            story.append(Spacer(1, 3))
            story.append(Paragraph(f"<b>Doctor Consultation Notes:</b> {prediction_data['doctor_notes']}", body))

    # Medical Disclaimer Box
    story.append(Spacer(1, 10))
    disclaimer_text = (
        "<b>IMPORTANT MEDICAL DISCLAIMER:</b> This application is an educational AI "
        "decision-support prototype, not a medical diagnostic system. Its predictions must "
        "never be presented as confirmed diagnoses and do not replace medical tests, "
        "clinical interpretation, or professional medical advice."
    )
    t_disc = Table([[Paragraph(disclaimer_text, body)]], colWidths=[174 * mm])
    t_disc.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), warn_bg),
                ("BOX", (0, 0), (-1, -1), 1, warn_border),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(t_disc)

    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    if output_path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(pdf_bytes)

    return pdf_bytes
