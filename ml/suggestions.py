from typing import Any, Dict, List, Optional


def generate_post_prediction_suggestions(
    risk_category: str,
    predicted_class: str,
    probability: Optional[float],
    input_parameters: Dict[str, Any],
    explanation: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """
    Generate structured educational follow-up suggestions grounded in the model's
    risk category and top SHAP/attribution drivers. Strictly non-diagnostic.
    """
    suggestions: List[Dict[str, str]] = []
    rc_lower = (risk_category or "").lower()

    if "high" in rc_lower:
        suggestions.append(
            {
                "category": "Clinical Follow-Up",
                "title": "Schedule a Professional Clinical Consultation",
                "detail": (
                    "The model placed these parameters in an elevated risk category. Consider "
                    "sharing the downloadable PDF summary with a qualified physician and discussing "
                    "standardized confirmatory blood tests (such as fasting plasma glucose, HbA1c, "
                    "or an oral glucose tolerance test)."
                ),
            }
        )
    elif "moderate" in rc_lower:
        suggestions.append(
            {
                "category": "Preventive Review",
                "title": "Monitor Metabolic Trends & Discuss at Routine Checkup",
                "detail": (
                    "Your inputs fall in a moderate estimated risk band. Tracking blood-test trends "
                    "over time and reviewing preventive nutrition and physical activity goals with a "
                    "healthcare provider can help keep metabolic markers on track."
                ),
            }
        )
    else:
        suggestions.append(
            {
                "category": "Wellness Maintenance",
                "title": "Continue Routine Health Habits & Periodic Screening",
                "detail": (
                    "The model estimated low risk for the entered parameters. Maintain balanced meals, "
                    "regular exercise, hydration, and routine periodic checkups as recommended by your clinician."
                ),
            }
        )

    # Feature-specific educational tips driven by top positive SHAP / attribution drivers
    contributions = (explanation or {}).get("contributions") or []
    positive_drivers = [c for c in contributions if c.get("direction") == "positive"][:3]

    for item in positive_drivers:
        fname = str(item.get("feature", ""))
        fval = item.get("input_value")
        low = fname.lower()

        if any(k in low for k in ("glucose", "sugar")):
            suggestions.append(
                {
                    "category": "Glycemic Focus",
                    "title": f"Review {fname} ({fval})",
                    "detail": (
                        f"'{fname}' contributed positively toward the model's risk score. Discussing "
                        "fasting vs. post-meal glycemic control, fiber-rich low-glycemic food choices, "
                        "and repeat laboratory confirmation with a clinician is recommended."
                    ),
                }
            )
        elif any(k in low for k in ("hba1c", "a1c")):
            suggestions.append(
                {
                    "category": "Long-Term Glycemic Index",
                    "title": f"Discuss {fname} ({fval})",
                    "detail": (
                        f"'{fname}' had an upward influence on the prediction. Because HbA1c reflects "
                        "2–3 month average blood glucose, consider reviewing longitudinal lab trends "
                        "with a healthcare professional."
                    ),
                }
            )
        elif any(k in low for k in ("bmi", "weight", "waist")):
            suggestions.append(
                {
                    "category": "Body Composition",
                    "title": f"Lifestyle Support for {fname} ({fval})",
                    "detail": (
                        f"'{fname}' increased the mathematical risk estimate. Gradual, sustainable "
                        "physical activity (e.g., 150 minutes/week of moderate aerobic + resistance "
                        "training as cleared by your doctor) supports insulin sensitivity."
                    ),
                }
            )
        elif any(k in low for k in ("bp", "pressure", "hypertens")):
            suggestions.append(
                {
                    "category": "Cardiovascular Check",
                    "title": f"Monitor {fname} ({fval})",
                    "detail": (
                        f"'{fname}' contributed upward to the risk score. Keeping blood pressure logs "
                        "and reviewing sodium intake and stress management with a doctor supports "
                        "overall cardiometabolic health."
                    ),
                }
            )
        elif "insulin" in low:
            suggestions.append(
                {
                    "category": "Insulin Sensitivity",
                    "title": f"Discuss {fname} ({fval})",
                    "detail": (
                        f"'{fname}' contributed positively to the model estimate. Regular movement, "
                        "adequate sleep, and clinician-guided metabolic evaluation help assess insulin resistance."
                    ),
                }
            )
        else:
            suggestions.append(
                {
                    "category": "Key Model Factor",
                    "title": f"Notable Input: {fname} ({fval})",
                    "detail": (
                        f"In the Explainable AI breakdown, '{fname}' pushed the predicted risk score "
                        "higher. Review this measurement alongside your complete medical history with a professional."
                    ),
                }
            )

    suggestions.append(
        {
            "category": "Safety Reminder",
            "title": "Educational Prototype — Not Medical Advice",
            "detail": (
                "Always rely on certified laboratory diagnostics and a licensed healthcare professional "
                "before making medication, dietary, or clinical decisions."
            ),
        }
    )
    return suggestions
