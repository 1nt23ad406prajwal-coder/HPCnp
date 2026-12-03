import json
from pathlib import Path
from typing import Any, Dict, Optional
import joblib


class ModelRegistryStore:
    """Manages versioned model registry metadata and artifact loading."""

    def __init__(self, registry_path: str | Path):
        self.registry_path = Path(registry_path)
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.registry_path.exists():
            self._write({"active_model_uid": None, "models": {}})

    def _read(self) -> Dict[str, Any]:
        with self.registry_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: Dict[str, Any]) -> None:
        with self.registry_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def register_model(self, model_record: Dict[str, Any], activate: bool = False) -> None:
        data = self._read()
        uid = model_record["model_uid"]
        data["models"][uid] = {
            "model_uid": uid,
            "name": model_record["name"],
            "algorithm": model_record["algorithm"],
            "version": model_record["version"],
            "dataset_id": model_record["dataset_id"],
            "dataset_version": model_record["dataset_version"],
            "target_column": model_record["target_column"],
            "feature_columns": model_record["feature_columns"],
            "artifact_path": model_record["artifact_path"],
            "metrics": model_record.get("metrics", {}),
        }
        if activate:
            data["active_model_uid"] = uid
        self._write(data)

    def set_active(self, model_uid: str) -> None:
        data = self._read()
        data["active_model_uid"] = model_uid
        self._write(data)

    def get_active_uid(self) -> Optional[str]:
        return self._read().get("active_model_uid")

    @staticmethod
    def load_artifact(artifact_path: str | Path) -> Dict[str, Any]:
        path = Path(artifact_path)
        if not path.exists():
            raise FileNotFoundError(f"Model artifact not found: {artifact_path}")
        return joblib.load(path)
