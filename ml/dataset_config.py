import json
from pathlib import Path
from typing import Any, Dict, List, Optional


class DatasetConfigStore:
    """Centralized JSON store for dataset metadata and column configurations."""

    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path)
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            self._write({"active_dataset_uid": None, "datasets": {}})

    def _read(self) -> Dict[str, Any]:
        with self.config_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: Dict[str, Any]) -> None:
        with self.config_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def upsert_dataset(
        self,
        dataset_uid: str,
        dataset_name: str,
        file_path: str,
        target_column: Optional[str] = None,
        feature_columns: Optional[List[str]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        store = self._read()
        existing = store["datasets"].get(dataset_uid, {})
        entry = {
            **existing,
            "dataset_uid": dataset_uid,
            "dataset_name": dataset_name,
            "file_path": file_path,
            "target_column": target_column if target_column is not None else existing.get("target_column"),
            "feature_columns": (
                feature_columns if feature_columns is not None else existing.get("feature_columns", [])
            ),
        }
        if extra:
            entry.update(extra)
        store["datasets"][dataset_uid] = entry
        self._write(store)
        return entry

    def set_active(self, dataset_uid: str) -> None:
        store = self._read()
        store["active_dataset_uid"] = dataset_uid
        self._write(store)

    def remove_dataset(self, dataset_uid: str) -> None:
        store = self._read()
        store["datasets"].pop(dataset_uid, None)
        if store.get("active_dataset_uid") == dataset_uid:
            remaining = list(store["datasets"].keys())
            store["active_dataset_uid"] = remaining[0] if remaining else None
        self._write(store)

    def get_dataset(self, dataset_uid: str) -> Optional[Dict[str, Any]]:
        return self._read()["datasets"].get(dataset_uid)

    def get_active(self) -> Optional[Dict[str, Any]]:
        store = self._read()
        uid = store.get("active_dataset_uid")
        return store["datasets"].get(uid) if uid else None
