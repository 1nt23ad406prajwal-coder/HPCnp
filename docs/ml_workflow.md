# Machine Learning & Explainable AI Workflow

```mermaid
flowchart TD
    A["Configured CSV Dataset"] --> B["Stratified Train/Test Split (80/20)<br/>(Before Any Fitting — Prevents Data Leakage)"]
    B --> C["ColumnTransformer<br/>Numeric: Median Imputer + StandardScaler<br/>Categorical: Mode Imputer + OneHotEncoder"]
    C --> D["6 Classifiers<br/>LogReg, DecisionTree, RandomForest, SVM, KNN, GradientBoosting"]
    D --> E["Optional Sigmoid Calibration<br/>(CalibratedClassifierCV)"]
    E --> F["Evaluation on Held-Out Test Set + Stratified K-Fold CV<br/>Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix"]
    F --> G["Composite Selection Score<br/>(0.35*F1 + 0.30*AUC + 0.20*CV_F1 + 0.15*Recall)"]
    G --> H["Versioned Joblib Bundle + DB Registry"]
    H --> I["Inference + SHAP Attribution<br/>(TreeExplainer / LinearExplainer / KernelExplainer + Fallback)"]
```

## Medical Safety & Calibration Policy

- Probabilities are only surfaced as calibrated confidence estimates when `is_calibrated` is verified.
- Model risk categories are derived from documented probability thresholds and are strictly framed as educational decision-support outputs, never confirmed diagnoses.
- SHAP feature contributions reflect input sensitivity in the mathematical model and do not establish clinical causation.
