from __future__ import annotations

import os
import io
import re
import json
from datetime import datetime
from typing import List, Dict

from .schemas_agents import DevOutput

SAFE_PATH_RE = re.compile(r"^[A-Za-z0-9_./\\-]+$")


def _sanitize_relpath(p: str) -> str:
    p = p.replace("\\", "/").strip()
    # Remove drive letters and leading slashes
    p = re.sub(r"^[A-Za-z]:", "", p)
    p = p.lstrip("/")
    # No path traversal
    norm = os.path.normpath(p)
    if norm.startswith("..") or norm.startswith("/" ) or norm.startswith("\\"):
        raise ValueError(f"Unsafe artifact path: {p}")
    if not SAFE_PATH_RE.match(norm):
        raise ValueError(f"Invalid characters in path: {p}")
    return norm


def get_run_artifacts_dir(project_id: int, run_id: str) -> str:
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    folder = f"{ts}_{run_id}"
    base = os.path.join(os.path.dirname(__file__), "..", "artifacts", f"project_{project_id}", folder)
    base = os.path.normpath(base)
    os.makedirs(base, exist_ok=True)
    return base


def write_dev_output(dev: DevOutput, base_dir: str) -> List[Dict[str, str]]:
    manifest: List[Dict[str, str]] = []
    for art in dev.artifacts:
        rel = _sanitize_relpath(art.path)
        abs_path = os.path.normpath(os.path.join(base_dir, rel))
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)
        # Write text content as UTF-8
        with io.open(abs_path, "w", encoding="utf-8") as f:
            f.write(art.content or "")
        bcount = os.path.getsize(abs_path)
        manifest.append({
            "path": rel,
            "abs_path": abs_path,
            "language": art.language,
            "bytes": str(bcount),
        })
    # Also write a manifest.json for convenience
    with io.open(os.path.join(base_dir, "manifest.json"), "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)
    return manifest
