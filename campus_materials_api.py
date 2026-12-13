"""Authenticated catalog and file routes for shared course and exam materials."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse


DATA_DIR = Path(__file__).resolve().parent / "data" / "materials"
FILES_DIR = DATA_DIR / "files"


def _download_name(title: str, suffix: str) -> str:
    safe_title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", title)
    safe_title = re.sub(r"\s+", " ", safe_title).strip(" .-")[:140]
    return (safe_title or "CampusSync material") + suffix


def _read_json(name: str) -> dict:
    try:
        return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Campus materials are not installed on this server") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Campus materials could not be loaded") from exc


def create_materials_router(get_current_user) -> APIRouter:
    router = APIRouter(tags=["campus-materials"])

    @router.get("/api/materials")
    def list_materials(
        section: Optional[str] = Query(default=None, max_length=32),
        course_code: Optional[str] = Query(default=None, max_length=24),
        resource_type: Optional[str] = Query(default=None, max_length=40),
        _user=Depends(get_current_user),
    ):
        catalog = _read_json("resources.json")
        items = catalog.get("items", [])
        if section:
            items = [item for item in items if item.get("section") == section]
        if course_code:
            items = [item for item in items if item.get("course_code", "").casefold() == course_code.casefold()]
        if resource_type:
            items = [item for item in items if item.get("resource_type") == resource_type]
        response_items = []
        for item in items:
            record = dict(item)
            local_name = record.pop("file_name", None)
            record["download_name"] = _download_name(
                str(record.get("title", "CampusSync material")),
                Path(local_name).suffix if local_name else "",
            )
            record["available_locally"] = bool(
                record.get("available_locally") and local_name and (FILES_DIR / local_name).is_file()
            )
            response_items.append(record)
        return {
            "academic_year": catalog.get("academic_year", "2026-27"),
            "source_folder": catalog.get("source_folder"),
            "total": len(response_items),
            "items": response_items,
        }

    @router.get("/api/materials/{material_id}/file")
    def get_material_file(material_id: str, _user=Depends(get_current_user)):
        catalog = _read_json("resources.json")
        item = next((entry for entry in catalog.get("items", []) if entry.get("id") == material_id), None)
        if item is None:
            raise HTTPException(status_code=404, detail="Material not found")
        file_name = item.get("file_name")
        if not file_name or Path(file_name).name != file_name:
            raise HTTPException(status_code=404, detail="This file is available in its source Drive folder")
        path = (FILES_DIR / file_name).resolve()
        if path.parent != FILES_DIR.resolve() or not path.is_file():
            raise HTTPException(status_code=404, detail="The local copy is unavailable; open the source Drive item")
        return FileResponse(path, media_type=item.get("mime_type", "application/octet-stream"), headers={"Content-Disposition": "inline"})

    @router.get("/api/exam-guide")
    def get_exam_guide(_user=Depends(get_current_user)):
        return _read_json("exam_guide.json")

    @router.get("/api/opportunities/scholarships")
    def get_scholarships(_user=Depends(get_current_user)):
        return _read_json("scholarships.json")

    return router
