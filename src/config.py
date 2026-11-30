"""Configuration loader, path resolution, hashing, and structured run manifests."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    root = project_root()
    path = Path(config_path) if config_path else root / "configs" / "project.yaml"
    if not path.is_absolute():
        path = root / path
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["_root"] = str(root)
    cfg["_config_path"] = str(path.relative_to(root).as_posix())
    cfg["_config_sha256"] = file_sha256(path)
    return cfg


def resolve_path(cfg: dict[str, Any], key: str) -> Path:
    root = Path(cfg["_root"])
    rel = cfg["paths"][key]
    p = Path(rel)
    return p if p.is_absolute() else (root / p)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_run_manifest(
    cfg: dict[str, Any],
    stage: str,
    status: str,
    started_at: dt.datetime,
    metrics: dict[str, Any],
    inputs: dict[str, str] | None = None,
    outputs: list[str] | None = None,
    error: str | None = None,
) -> Path:
    ended_at = dt.datetime.now(dt.timezone.utc)
    logs_dir = resolve_path(cfg, "logs_dir")
    logs_dir.mkdir(parents=True, exist_ok=True)
    ts = ended_at.strftime("%Y%m%dT%H%M%SZ")
    out_path = logs_dir / f"run_{stage}_{ts}.json"
    payload = {
        "stage": stage,
        "status": status,
        "started_utc": started_at.isoformat(),
        "ended_utc": ended_at.isoformat(),
        "elapsed_seconds": round((ended_at - started_at).total_seconds(), 3),
        "config_path": cfg["_config_path"],
        "config_sha256": cfg["_config_sha256"],
        "inputs": inputs or {},
        "outputs": outputs or [],
        "metrics": metrics,
        "error": error,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_path
