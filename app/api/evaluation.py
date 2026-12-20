"""FastAPI endpoints for the Phase 7 research dashboard."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from evaluation import dashboard_data

router = APIRouter(prefix="/evaluation", tags=["Research Dashboard"])


class PauseRequest(BaseModel):
    experiment: str = "phase6.2"


def _resolve(experiment: str) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    directory, manifest, status = dashboard_data._load_experiment(experiment)
    if not directory.exists():
        raise HTTPException(status_code=404, detail=f"Unknown experiment: {experiment}")
    return directory, manifest, status


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


@router.get("/experiments")
def experiments() -> dict[str, Any]:
    return {
        "experiments": dashboard_data._experiments(),
        "corrections": dashboard_data._corrections(),
        "splits": dashboard_data._load_splits(),
    }


@router.get("/dashboard")
def dashboard(experiment: str = Query(default="phase6.2")) -> dict[str, Any]:
    return dashboard_data.build_dashboard_payload(experiment)


@router.get("/row")
def row(
    experiment: str = Query(default="phase6.2"),
    question_id: str = Query(...),
    config: str = Query(...),
) -> dict[str, Any]:
    directory, manifest, status = _resolve(experiment)
    version = (
        manifest.get("experiment_version")
        if isinstance(manifest, dict) and manifest.get("experiment_version")
        else status.get("experiment_version") if isinstance(status, dict) else None
    )
    benchmark = dashboard_data._canonical(
        dashboard_data._load_jsonl(directory / "benchmark.jsonl"), "architecture", version
    )
    ablations = dashboard_data._canonical(
        dashboard_data._load_jsonl(directory / "ablations.jsonl"), "variant", version
    )
    found = benchmark.get((question_id, config)) or ablations.get((question_id, config))
    if found is None:
        raise HTTPException(status_code=404, detail="Row not found")
    return {
        "experiment": experiment,
        "row": found,
        "evidence": (found.get("evidence") or {}),
        "note": "Full snippets, object IDs, retrieval trace, and evidence assessment are included in the row/evidence.",
    }


@router.post("/pause")
def pause(request: PauseRequest) -> dict[str, Any]:
    directory, _, status = _resolve(request.experiment)
    pause_file = directory / "pause.flag"
    pause_file.write_text(dashboard_data._utc(), encoding="utf-8")
    return {
        "paused": True,
        "experiment": request.experiment,
        "pause_file": str(pause_file.relative_to(dashboard_data.ROOT)),
        "status": status,
    }


@router.post("/resume")
def resume(request: PauseRequest) -> dict[str, Any]:
    directory, _, status = _resolve(request.experiment)
    pause_file = directory / "pause.flag"
    pause_file.unlink(missing_ok=True)
    return {
        "resumed": True,
        "experiment": request.experiment,
        "pause_file_removed": True,
        "status": status,
    }


@router.get("/export")
def export(
    experiment: str = Query(default="phase6.2"),
    format: str = Query(default="json", pattern="^(json|csv)$"),
    scope: str = Query(default="questions", pattern="^(questions|payload)$"),
) -> Response:
    directory, _, _ = _resolve(experiment)
    if scope == "payload":
        payload = dashboard_data.build_dashboard_payload(experiment)
        if format == "json":
            content = json.dumps(payload, indent=2, default=str)
            return Response(
                content=content,
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{experiment}-dashboard.json"'},
            )
        content = json.dumps(payload, indent=2, default=str)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{experiment}-dashboard.json"'},
        )

    _, manifest, status = _resolve(experiment)
    version = (
        manifest.get("experiment_version")
        if isinstance(manifest, dict) and manifest.get("experiment_version")
        else status.get("experiment_version") if isinstance(status, dict) else None
    )
    benchmark, ablations = dashboard_data._suite_rows(directory, version)
    rows = benchmark + ablations
    summaries = dashboard_data._question_summaries(rows, dashboard_data._load_splits())
    if format == "json":
        content = json.dumps(summaries, indent=2, default=str)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{experiment}-questions.json"'},
        )
    buffer = io.StringIO()
    fieldnames = sorted({key for row in summaries for key in row})
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(summaries)
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{experiment}-questions.csv"'},
    )