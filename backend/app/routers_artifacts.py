from __future__ import annotations

import io
import os
import zipfile
from datetime import datetime
from typing import List, Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

router = APIRouter()

ARTIFACTS_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "artifacts"))


def _project_dir(project_id: int) -> str:
    return os.path.join(ARTIFACTS_ROOT, f"project_{project_id}")


def _list_runs(project_id: int) -> List[Dict[str, str]]:
    pdir = _project_dir(project_id)
    if not os.path.isdir(pdir):
        return []
    runs: List[Dict[str, str]] = []
    for name in sorted(os.listdir(pdir), reverse=True):
        full = os.path.join(pdir, name)
        if not os.path.isdir(full):
            continue
        # Expect folder name: <timestamp>_<run_id>
        parts = name.split("_")
        ts = parts[0] if parts else name
        run_id = parts[1] if len(parts) > 1 else name
        runs.append({"run_id": run_id, "artifact_dir": full, "started_at": ts})
    return runs


@router.get("/projects/{project_id}/runs")
async def list_project_runs(project_id: int):
    return _list_runs(project_id)


@router.get("/projects/{project_id}/runs/{run_id}/manifest")
async def get_manifest(project_id: int, run_id: str):
    runs = _list_runs(project_id)
    for r in runs:
        if r["run_id"] == run_id:
            manifest = os.path.join(r["artifact_dir"], "manifest.json")
            if not os.path.isfile(manifest):
                raise HTTPException(status_code=404, detail="manifest.json not found")
            import json
            with open(manifest, "r", encoding="utf-8") as f:
                return json.load(f)
    raise HTTPException(status_code=404, detail="run not found")


@router.get("/projects/{project_id}/runs/{run_id}/zip")
async def download_zip(project_id: int, run_id: str):
    runs = _list_runs(project_id)
    for r in runs:
        if r["run_id"] == run_id:
            base = r["artifact_dir"]
            if not os.path.isdir(base):
                raise HTTPException(status_code=404, detail="artifact dir not found")
            # Stream a zip in-memory
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, _, files in os.walk(base):
                    for fn in files:
                        full = os.path.join(root, fn)
                        rel = os.path.relpath(full, base)
                        zf.write(full, rel)
            buf.seek(0)
            return StreamingResponse(buf, media_type="application/zip", headers={
                "Content-Disposition": f"attachment; filename=project_{project_id}_{run_id}.zip"
            })
    raise HTTPException(status_code=404, detail="run not found")
