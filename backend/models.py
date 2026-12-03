import json
from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash
from backend.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


VALID_ROLES = ("user", "doctor")


class Hospital(db.Model):
    __tablename__ = "hospitals"

    id = db.Column(db.Integer, primary_key=True)
    hospital_code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    contact_email = db.Column(db.String(150), nullable=True)
    contact_phone = db.Column(db.String(50), nullable=True)
    address = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    users = db.relationship("User", back_populates="hospital", lazy="dynamic")
    doctors = db.relationship("Doctor", back_populates="hospital", lazy="dynamic")
    patients = db.relationship("Patient", back_populates="hospital", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "hospital_code": self.hospital_code,
            "name": self.name,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "address": self.address,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="user")
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    hospital = db.relationship("Hospital", back_populates="users")
    doctor_profile = db.relationship("Doctor", back_populates="user", uselist=False)
    audit_logs = db.relationship("AuditLog", back_populates="user", lazy="dynamic")

    def set_password(self, raw_password: str) -> None:
        if not raw_password or len(raw_password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "hospital_id": self.hospital_id,
            "hospital_name": self.hospital.name if self.hospital else None,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Doctor(db.Model):
    __tablename__ = "doctors"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=False)
    doctor_code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    department = db.Column(db.String(120), nullable=False, default="Endocrinology")
    specialization = db.Column(db.String(150), nullable=True)
    license_number = db.Column(db.String(80), nullable=True)
    contact_phone = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="doctor_profile")
    hospital = db.relationship("Hospital", back_populates="doctors")
    patients = db.relationship("Patient", back_populates="assigned_doctor", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "hospital_id": self.hospital_id,
            "hospital_name": self.hospital.name if self.hospital else None,
            "doctor_code": self.doctor_code,
            "full_name": self.full_name,
            "department": self.department,
            "specialization": self.specialization,
            "license_number": self.license_number,
            "contact_phone": self.contact_phone,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    patient_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id"), nullable=True)
    assigned_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=True)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    full_name = db.Column(db.String(150), nullable=False)
    age = db.Column(db.Integer, nullable=True)
    gender = db.Column(db.String(32), nullable=True)
    contact_phone = db.Column(db.String(50), nullable=True)
    contact_email = db.Column(db.String(150), nullable=True)
    address = db.Column(db.Text, nullable=True)
    medical_history = db.Column(db.Text, nullable=True)
    is_synthetic = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    hospital = db.relationship("Hospital", back_populates="patients")
    assigned_doctor = db.relationship("Doctor", back_populates="patients")
    lab_reports = db.relationship(
        "LabReport", back_populates="patient", cascade="all, delete-orphan", lazy="dynamic"
    )
    predictions = db.relationship(
        "Prediction", back_populates="patient", cascade="all, delete-orphan", lazy="dynamic"
    )

    def to_dict(self, include_relations: bool = False):
        data = {
            "id": self.id,
            "patient_uid": self.patient_uid,
            "hospital_id": self.hospital_id,
            "hospital_name": self.hospital.name if self.hospital else None,
            "assigned_doctor_id": self.assigned_doctor_id,
            "assigned_doctor_name": self.assigned_doctor.full_name if self.assigned_doctor else None,
            "created_by_user_id": self.created_by_user_id,
            "full_name": self.full_name,
            "age": self.age,
            "gender": self.gender,
            "contact_phone": self.contact_phone,
            "contact_email": self.contact_email,
            "address": self.address,
            "medical_history": self.medical_history,
            "is_synthetic": self.is_synthetic,
            "lab_reports_count": self.lab_reports.count(),
            "predictions_count": self.predictions.count(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_relations:
            data["lab_reports"] = [
                r.to_dict() for r in self.lab_reports.order_by(LabReport.test_date.desc()).all()
            ]
            data["predictions"] = [
                p.to_dict() for p in self.predictions.order_by(Prediction.created_at.desc()).all()
            ]
        return data


class LabReport(db.Model):
    __tablename__ = "lab_reports"

    id = db.Column(db.Integer, primary_key=True)
    report_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    entered_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    test_date = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    test_name = db.Column(db.String(150), nullable=False, default="Blood Glucose & Metabolic Panel")
    parameters_json = db.Column(db.Text, nullable=False, default="{}")
    units_json = db.Column(db.Text, nullable=True, default="{}")
    reference_ranges_json = db.Column(db.Text, nullable=True, default="{}")
    image_filename = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = db.relationship("Patient", back_populates="lab_reports")
    predictions = db.relationship("Prediction", back_populates="lab_report", lazy="dynamic")

    def get_parameters(self) -> dict:
        return json.loads(self.parameters_json or "{}")

    def get_units(self) -> dict:
        return json.loads(self.units_json or "{}")

    def get_reference_ranges(self) -> dict:
        return json.loads(self.reference_ranges_json or "{}")

    def to_dict(self):
        return {
            "id": self.id,
            "report_uid": self.report_uid,
            "patient_id": self.patient_id,
            "patient_uid": self.patient.patient_uid if self.patient else None,
            "patient_name": self.patient.full_name if self.patient else None,
            "entered_by_user_id": self.entered_by_user_id,
            "test_date": self.test_date.isoformat() if self.test_date else None,
            "test_name": self.test_name,
            "parameters": self.get_parameters(),
            "units": self.get_units(),
            "reference_ranges": self.get_reference_ranges(),
            "image_filename": self.image_filename,
            "image_url": f"/api/uploads/images/{self.image_filename}" if self.image_filename else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Dataset(db.Model):
    __tablename__ = "datasets"

    id = db.Column(db.Integer, primary_key=True)
    dataset_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    source = db.Column(db.String(200), nullable=False, default="Manual CSV Upload")
    version = db.Column(db.String(50), nullable=False, default="1.0")
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)
    num_rows = db.Column(db.Integer, nullable=False, default=0)
    num_columns = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, default=False, nullable=False)
    uploaded_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    validation_report_json = db.Column(db.Text, nullable=True)
    uploaded_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    configurations = db.relationship(
        "DatasetConfiguration", back_populates="dataset", cascade="all, delete-orphan", lazy="dynamic"
    )
    models = db.relationship("MLModel", back_populates="dataset", lazy="dynamic")

    def get_validation_report(self):
        return json.loads(self.validation_report_json) if self.validation_report_json else None

    def get_current_configuration(self):
        return (
            self.configurations.filter_by(is_current=True)
            .order_by(DatasetConfiguration.created_at.desc())
            .first()
        )

    def to_dict(self, include_validation: bool = False):
        current_cfg = self.get_current_configuration()
        data = {
            "id": self.id,
            "dataset_uid": self.dataset_uid,
            "name": self.name,
            "source": self.source,
            "version": self.version,
            "original_filename": self.original_filename,
            "file_path": self.file_path,
            "file_size_bytes": self.file_size_bytes,
            "num_rows": self.num_rows,
            "num_columns": self.num_columns,
            "is_active": self.is_active,
            "uploaded_by_user_id": self.uploaded_by_user_id,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "current_configuration": current_cfg.to_dict() if current_cfg else None,
        }
        if include_validation:
            data["validation_report"] = self.get_validation_report()
        return data


class DatasetConfiguration(db.Model):
    __tablename__ = "dataset_configurations"

    id = db.Column(db.Integer, primary_key=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("datasets.id"), nullable=False, index=True)
    target_column = db.Column(db.String(120), nullable=False)
    positive_label = db.Column(db.String(80), nullable=True)
    problem_type = db.Column(db.String(50), nullable=False, default="classification")
    is_current = db.Column(db.Boolean, default=True, nullable=False)
    config_json = db.Column(db.Text, nullable=True, default="{}")
    configured_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    dataset = db.relationship("Dataset", back_populates="configurations")
    features = db.relationship(
        "DatasetFeature", back_populates="configuration", cascade="all, delete-orphan", lazy="dynamic"
    )

    def to_dict(self):
        feats = [f.to_dict() for f in self.features.all()]
        return {
            "id": self.id,
            "dataset_id": self.dataset_id,
            "target_column": self.target_column,
            "positive_label": self.positive_label,
            "problem_type": self.problem_type,
            "is_current": self.is_current,
            "config": json.loads(self.config_json or "{}"),
            "feature_columns": [f["column_name"] for f in feats if f["is_selected"]],
            "features": feats,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DatasetFeature(db.Model):
    __tablename__ = "dataset_features"

    id = db.Column(db.Integer, primary_key=True)
    configuration_id = db.Column(
        db.Integer, db.ForeignKey("dataset_configurations.id"), nullable=False, index=True
    )
    column_name = db.Column(db.String(120), nullable=False)
    mapped_name = db.Column(db.String(120), nullable=True)
    data_type = db.Column(db.String(32), nullable=False, default="numerical")
    is_selected = db.Column(db.Boolean, default=True, nullable=False)
    unit = db.Column(db.String(50), nullable=True)
    min_val = db.Column(db.Float, nullable=True)
    max_val = db.Column(db.Float, nullable=True)
    mean_val = db.Column(db.Float, nullable=True)
    missing_count = db.Column(db.Integer, default=0, nullable=False)

    configuration = db.relationship("DatasetConfiguration", back_populates="features")

    def to_dict(self):
        return {
            "id": self.id,
            "configuration_id": self.configuration_id,
            "column_name": self.column_name,
            "mapped_name": self.mapped_name or self.column_name,
            "data_type": self.data_type,
            "is_selected": self.is_selected,
            "unit": self.unit,
            "min_val": self.min_val,
            "max_val": self.max_val,
            "mean_val": self.mean_val,
            "missing_count": self.missing_count,
        }


class MLModel(db.Model):
    __tablename__ = "models"

    id = db.Column(db.Integer, primary_key=True)
    model_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    algorithm = db.Column(db.String(100), nullable=False)
    version = db.Column(db.String(50), nullable=False)
    dataset_id = db.Column(db.Integer, db.ForeignKey("datasets.id"), nullable=False, index=True)
    dataset_version = db.Column(db.String(50), nullable=False)
    target_column = db.Column(db.String(120), nullable=False)
    feature_columns_json = db.Column(db.Text, nullable=False)
    feature_metadata_json = db.Column(db.Text, nullable=True, default="{}")
    preprocessing_version = db.Column(db.String(50), nullable=False, default="1.0")
    training_config_json = db.Column(db.Text, nullable=True, default="{}")
    artifact_path = db.Column(db.String(500), nullable=False)
    is_active = db.Column(db.Boolean, default=False, nullable=False)
    is_calibrated = db.Column(db.Boolean, default=False, nullable=False)
    trained_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    trained_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    dataset = db.relationship("Dataset", back_populates="models")
    metrics = db.relationship(
        "ModelMetric", back_populates="model", uselist=False, cascade="all, delete-orphan"
    )
    predictions = db.relationship("Prediction", back_populates="model", lazy="dynamic")

    def get_feature_columns(self) -> list:
        return json.loads(self.feature_columns_json or "[]")

    def get_feature_metadata(self) -> dict:
        return json.loads(self.feature_metadata_json or "{}")

    def to_dict(self, include_metrics: bool = True):
        data = {
            "id": self.id,
            "model_uid": self.model_uid,
            "name": self.name,
            "algorithm": self.algorithm,
            "version": self.version,
            "dataset_id": self.dataset_id,
            "dataset_name": self.dataset.name if self.dataset else None,
            "dataset_version": self.dataset_version,
            "target_column": self.target_column,
            "feature_columns": self.get_feature_columns(),
            "feature_metadata": self.get_feature_metadata(),
            "preprocessing_version": self.preprocessing_version,
            "training_config": json.loads(self.training_config_json or "{}"),
            "artifact_path": self.artifact_path,
            "is_active": self.is_active,
            "is_calibrated": self.is_calibrated,
            "trained_at": self.trained_at.isoformat() if self.trained_at else None,
        }
        if include_metrics and self.metrics:
            data["metrics"] = self.metrics.to_dict()
        return data


class ModelMetric(db.Model):
    __tablename__ = "model_metrics"

    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey("models.id"), unique=True, nullable=False)
    accuracy = db.Column(db.Float, nullable=False)
    precision_score = db.Column(db.Float, nullable=False)
    recall_score = db.Column(db.Float, nullable=False)
    f1_score = db.Column(db.Float, nullable=False)
    roc_auc = db.Column(db.Float, nullable=True)
    cv_mean_f1 = db.Column(db.Float, nullable=True)
    cv_std_f1 = db.Column(db.Float, nullable=True)
    confusion_matrix_json = db.Column(db.Text, nullable=False, default="[]")
    roc_curve_json = db.Column(db.Text, nullable=True, default="{}")
    classification_report_json = db.Column(db.Text, nullable=True, default="{}")
    feature_importance_json = db.Column(db.Text, nullable=True, default="[]")
    evaluated_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    model = db.relationship("MLModel", back_populates="metrics")

    def to_dict(self):
        return {
            "id": self.id,
            "model_id": self.model_id,
            "accuracy": self.accuracy,
            "precision": self.precision_score,
            "recall": self.recall_score,
            "f1_score": self.f1_score,
            "roc_auc": self.roc_auc,
            "cv_mean_f1": self.cv_mean_f1,
            "cv_std_f1": self.cv_std_f1,
            "confusion_matrix": json.loads(self.confusion_matrix_json or "[]"),
            "roc_curve": json.loads(self.roc_curve_json or "{}"),
            "classification_report": json.loads(self.classification_report_json or "{}"),
            "feature_importance": json.loads(self.feature_importance_json or "[]"),
            "evaluated_at": self.evaluated_at.isoformat() if self.evaluated_at else None,
        }


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    prediction_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    lab_report_id = db.Column(db.Integer, db.ForeignKey("lab_reports.id"), nullable=True)
    model_id = db.Column(db.Integer, db.ForeignKey("models.id"), nullable=False, index=True)
    model_version = db.Column(db.String(50), nullable=False)
    requested_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    input_parameters_json = db.Column(db.Text, nullable=False)
    predicted_class = db.Column(db.String(80), nullable=False)
    risk_category = db.Column(db.String(80), nullable=False)
    probability = db.Column(db.Float, nullable=True)
    explanation_json = db.Column(db.Text, nullable=True)
    explanation_method = db.Column(db.String(80), nullable=True)
    suggestions_json = db.Column(db.Text, nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    escalated_to_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=True)
    escalation_status = db.Column(db.String(40), nullable=False, default="self_care")
    escalated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    doctor_notes = db.Column(db.Text, nullable=True)
    reviewed_by_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    patient = db.relationship("Patient", back_populates="predictions")
    lab_report = db.relationship("LabReport", back_populates="predictions")
    model = db.relationship("MLModel", back_populates="predictions")
    escalated_doctor = db.relationship("Doctor", foreign_keys=[escalated_to_doctor_id])
    reviewed_doctor = db.relationship("Doctor", foreign_keys=[reviewed_by_doctor_id])

    def to_dict(self):
        return {
            "id": self.id,
            "prediction_uid": self.prediction_uid,
            "patient_id": self.patient_id,
            "patient_uid": self.patient.patient_uid if self.patient else None,
            "patient_name": self.patient.full_name if self.patient else None,
            "lab_report_id": self.lab_report_id,
            "model_id": self.model_id,
            "model_name": self.model.name if self.model else None,
            "model_version": self.model_version,
            "input_parameters": json.loads(self.input_parameters_json or "{}"),
            "predicted_class": self.predicted_class,
            "risk_category": self.risk_category,
            "probability": self.probability,
            "is_calibrated": self.model.is_calibrated if self.model else False,
            "explanation": json.loads(self.explanation_json) if self.explanation_json else None,
            "explanation_method": self.explanation_method,
            "suggestions": json.loads(self.suggestions_json) if self.suggestions_json else [],
            "image_filename": self.image_filename,
            "image_url": f"/api/uploads/images/{self.image_filename}" if self.image_filename else None,
            "escalated_to_doctor_id": self.escalated_to_doctor_id,
            "escalated_doctor_name": self.escalated_doctor.full_name if self.escalated_doctor else None,
            "escalated_doctor_department": (
                self.escalated_doctor.department if self.escalated_doctor else None
            ),
            "escalation_status": self.escalation_status,
            "escalated_at": self.escalated_at.isoformat() if self.escalated_at else None,
            "doctor_notes": self.doctor_notes,
            "reviewed_by_doctor_id": self.reviewed_by_doctor_id,
            "reviewed_doctor_name": self.reviewed_doctor.full_name if self.reviewed_doctor else None,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class HPCBenchmark(db.Model):
    __tablename__ = "hpc_benchmarks"

    id = db.Column(db.Integer, primary_key=True)
    benchmark_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    model_id = db.Column(db.Integer, db.ForeignKey("models.id"), nullable=True)
    dataset_id = db.Column(db.Integer, db.ForeignKey("datasets.id"), nullable=True)
    run_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    total_records = db.Column(db.Integer, nullable=False)
    worker_count = db.Column(db.Integer, nullable=False)
    batch_size = db.Column(db.Integer, nullable=True)
    sequential_time_sec = db.Column(db.Float, nullable=True)
    parallel_time_sec = db.Column(db.Float, nullable=True)
    sequential_throughput = db.Column(db.Float, nullable=True)
    parallel_throughput = db.Column(db.Float, nullable=True)
    speedup = db.Column(db.Float, nullable=True)
    efficiency_pct = db.Column(db.Float, nullable=True)
    cpu_utilization_pct = db.Column(db.Float, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "benchmark_uid": self.benchmark_uid,
            "model_id": self.model_id,
            "dataset_id": self.dataset_id,
            "total_records": self.total_records,
            "worker_count": self.worker_count,
            "batch_size": self.batch_size,
            "sequential_time_sec": self.sequential_time_sec,
            "parallel_time_sec": self.parallel_time_sec,
            "sequential_throughput": self.sequential_throughput,
            "parallel_throughput": self.parallel_throughput,
            "speedup": self.speedup,
            "efficiency_pct": self.efficiency_pct,
            "cpu_utilization_pct": self.cpu_utilization_pct,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    username = db.Column(db.String(80), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    resource_type = db.Column(db.String(80), nullable=False)
    resource_id = db.Column(db.String(80), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="success")
    ip_address = db.Column(db.String(64), nullable=True)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="audit_logs")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "status": self.status,
            "ip_address": self.ip_address,
            "details": self.details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
