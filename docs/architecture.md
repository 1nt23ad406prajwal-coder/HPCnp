# System Architecture

## Overview

**GlucoHPC** is a modular, full-stack clinical AI decision-support prototype combining a React + Vite frontend, a Flask REST API backend, a SQLAlchemy relational database, a dynamic Scikit-learn + SHAP ML pipeline, a Python Multiprocessing batch inference engine, and ReportLab PDF reporting.

## System Architecture Diagram

```mermaid
flowchart TB
    UI["React + Vite + Tailwind UI<br/>(Chart.js Visualizations)"] -->|HTTPS / REST JSON + JWT| API["Flask REST API<br/>(Auth, RBAC, Validation, Audit Logs)"]
    API --> DB[("SQLAlchemy ORM<br/>SQLite / PostgreSQL")]
    API --> DS["Dynamic Dataset Engine<br/>(dataset_manager, dataset_validator)"]
    API --> ML["ML Pipeline & Registry<br/>(preprocessing, train_model, evaluate, predict, SHAP)"]
    API --> HPC["Local HPC Parallel Engine<br/>(sequential.py, parallel.py, benchmark.py)"]
    API --> PDF["ReportLab PDF Generator<br/>(report_generator.py)"]
    ML --> ART[("Versioned Joblib Artifacts<br/>ml/saved_models/")]
```

## Use Case Diagram

```mermaid
flowchart LR
    Admin["Administrator"] -->|Manage Hospitals, Staff, Roles, Audit Logs| Sys["GlucoHPC System"]
    Doctor["Doctor"] -->|View Assigned Patients, Predict Risk, Inspect SHAP, Download PDF| Sys
    Lab["Laboratory Staff"] -->|Register Patients, Enter Lab Reports, Upload CSVs, Train & Benchmark| Sys
```

## Database ER Diagram

```mermaid
erDiagram
    HOSPITALS ||--o{ USERS : employs
    HOSPITALS ||--o{ DOCTORS : has
    HOSPITALS ||--o{ PATIENTS : registers
    USERS ||--o| DOCTORS : profile
    DOCTORS ||--o{ PATIENTS : assigned
    PATIENTS ||--o{ LAB_REPORTS : has
    PATIENTS ||--o{ PREDICTIONS : receives
    LAB_REPORTS ||--o{ PREDICTIONS : informs
    DATASETS ||--o{ DATASET_CONFIGURATIONS : configures
    DATASET_CONFIGURATIONS ||--o{ DATASET_FEATURES : defines
    DATASETS ||--o{ MODELS : trains
    MODELS ||--|| MODEL_METRICS : evaluated_by
    MODELS ||--o{ PREDICTIONS : generates
    MODELS ||--o{ HPC_BENCHMARKS : benchmarked_in
    USERS ||--o{ AUDIT_LOGS : triggers
```
