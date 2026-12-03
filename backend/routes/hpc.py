import os
import uuid
from flask import Blueprint, g, jsonify, request
from backend.extensions import db
from backend.models import Dataset, HPCBenchmark, MLModel
from backend.services.auth_service import log_audit, roles_required, token_required
from hpc.benchmark import load_records_for_benchmark, run_hpc_benchmark
from hpc.parallel import run_parallel_predictions
from hpc.sequential import run_sequential_predictions

hpc_bp = Blueprint("hpc", __name__, url_prefix="/api")


def _resolve_model_and_records(data: dict):
    model_id = data.get("model_id")
    if model_id:
        model = db.session.get(MLModel, int(model_id))
    else:
        model = MLModel.query.filter_by(is_active=True).first()
    if not model:
        raise LookupError("No active or specified trained model found.")

    records = data.get("records")
    if isinstance(records, list) and len(records) > 0:
        return model, records, model.dataset_id

    dataset_id = data.get("dataset_id") or model.dataset_id
    dataset = db.session.get(Dataset, int(dataset_id))
    if not dataset:
        raise LookupError("Dataset for HPC workload not found.")

    record_count = min(max(int(data.get("record_count", 1000)), 1), 25000)
    loaded = load_records_for_benchmark(
        csv_path=dataset.file_path,
        feature_columns=model.get_feature_columns(),
        target_records=record_count,
    )
    return model, loaded, dataset.id


@hpc_bp.route("/hpc/sequential", methods=["POST"])
@roles_required("doctor")
def hpc_sequential():
    data = request.get_json(silent=True) or {}
    try:
        model, records, _ = _resolve_model_and_records(data)
        res = run_sequential_predictions(model.artifact_path, records)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Sequential processing failed: {exc}"}), 500

    log_audit("hpc_sequential_run", "hpc", model.model_uid, details=f"Records={res['total_records']}")
    # Return full metrics and a preview of predictions to keep payload responsive
    return (
        jsonify(
            {
                **{k: v for k, v in res.items() if k != "predictions"},
                "predictions_preview": res["predictions"][:25],
            }
        ),
        200,
    )


@hpc_bp.route("/hpc/parallel", methods=["POST"])
@roles_required("doctor")
def hpc_parallel():
    data = request.get_json(silent=True) or {}
    worker_count = data.get("worker_count") or os.cpu_count() or 4
    batch_size = data.get("batch_size")
    try:
        model, records, _ = _resolve_model_and_records(data)
        res = run_parallel_predictions(
            model.artifact_path,
            records,
            worker_count=int(worker_count),
            batch_size=int(batch_size) if batch_size else None,
        )
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Parallel processing failed: {exc}"}), 500

    log_audit(
        "hpc_parallel_run",
        "hpc",
        model.model_uid,
        details=f"Records={res['total_records']}, Workers={res['worker_count']}",
    )
    return (
        jsonify(
            {
                **{k: v for k, v in res.items() if k != "predictions"},
                "predictions_preview": res["predictions"][:25],
            }
        ),
        200,
    )


@hpc_bp.route("/hpc/benchmark", methods=["GET", "POST"])
@token_required
def hpc_benchmark():
    if request.method == "GET":
        benchmarks = (
            HPCBenchmark.query.filter_by(run_by_user_id=g.current_user.id)
            .order_by(HPCBenchmark.created_at.desc())
            .limit(30)
            .all()
        )
        return (
            jsonify(
                {
                    "cpu_count": os.cpu_count() or 1,
                    "benchmarks": [b.to_dict() for b in benchmarks],
                    "latest": benchmarks[0].to_dict() if benchmarks else None,
                }
            ),
            200,
        )

    if g.current_user.role != "doctor":
        return jsonify({"error": "Forbidden: insufficient role permissions."}), 403

    data = request.get_json(silent=True) or {}
    worker_count = int(data.get("worker_count") or os.cpu_count() or 4)
    batch_size = data.get("batch_size")
    try:
        model, records, dataset_id = _resolve_model_and_records(data)
        bench = run_hpc_benchmark(
            artifact_path=model.artifact_path,
            records=records,
            worker_count=worker_count,
            batch_size=int(batch_size) if batch_size else None,
        )
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Benchmark execution failed: {exc}"}), 500

    record = HPCBenchmark(
        benchmark_uid=f"HPC-{uuid.uuid4().hex[:8].upper()}",
        model_id=model.id,
        dataset_id=dataset_id,
        run_by_user_id=g.current_user.id,
        total_records=bench["total_records"],
        worker_count=bench["worker_count"],
        batch_size=bench["batch_size"],
        sequential_time_sec=bench["sequential_time_sec"],
        parallel_time_sec=bench["parallel_time_sec"],
        sequential_throughput=bench["sequential_throughput"],
        parallel_throughput=bench["parallel_throughput"],
        speedup=bench["speedup"],
        efficiency_pct=bench["efficiency_pct"],
        cpu_utilization_pct=bench["cpu_utilization_pct"],
        notes=bench["notes"],
    )
    db.session.add(record)
    db.session.commit()

    log_audit(
        "hpc_benchmark_completed",
        "hpc_benchmark",
        record.benchmark_uid,
        details=f"Records={record.total_records}, Speedup={record.speedup}x",
    )
    return jsonify({"benchmark": record.to_dict(), "results_match": bench["results_match"]}), 201
