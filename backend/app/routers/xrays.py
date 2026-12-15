import secrets
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from ..config import settings
from ..deps import DB, CurrentDoctor
from ..models import Xray
from ..schemas import AnalysisResultsIn, XrayOut, XrayType
from ..services import ai_service, analysis, storage
from .patients import get_owned_patient

router = APIRouter(prefix="/api/xrays", tags=["x-rays"])


def _xray_load_options():
    return (
        joinedload(Xray.patient),
        joinedload(Xray.report),
        selectinload(Xray.findings),
    )


def get_owned_xray(db, xray_id: int, doctor_id: int) -> Xray:
    xray = db.scalar(
        select(Xray)
        .options(*_xray_load_options())
        .where(Xray.id == xray_id, Xray.doctor_id == doctor_id)
    )
    if xray is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "X-ray not found")
    return xray


@router.post("", response_model=XrayOut, status_code=status.HTTP_201_CREATED)
async def upload_xray(
    background_tasks: BackgroundTasks,
    doctor: CurrentDoctor,
    db: DB,
    patient_id: Annotated[int, Form()],
    file: Annotated[UploadFile, File()],
    xray_type: Annotated[XrayType, Form()] = "Panoramic",
):
    patient = get_owned_patient(db, patient_id, doctor.id)
    rel_path = await storage.save_xray_image(file, doctor.id)

    xray = Xray(
        doctor_id=doctor.id,
        patient_id=patient.id,
        xray_type=xray_type,
        file_path=rel_path,
        original_filename=(file.filename or "xray")[:255],
        status="pending",
    )
    db.add(xray)
    db.commit()
    db.refresh(xray)

    if ai_service.ai_runs_in_background():
        background_tasks.add_task(analysis.run_analysis, xray.id)
    return get_owned_xray(db, xray.id, doctor.id)


@router.get("", response_model=list[XrayOut])
def list_xrays(
    doctor: CurrentDoctor,
    db: DB,
    patient_id: int | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    stmt = select(Xray).options(*_xray_load_options()).where(Xray.doctor_id == doctor.id)
    if patient_id:
        stmt = stmt.where(Xray.patient_id == patient_id)
    return db.scalars(stmt.order_by(Xray.id.desc()).offset(skip).limit(limit)).all()


@router.get("/{xray_id}", response_model=XrayOut)
def get_xray(xray_id: int, doctor: CurrentDoctor, db: DB):
    return get_owned_xray(db, xray_id, doctor.id)


@router.get("/{xray_id}/image")
def get_xray_image(xray_id: int, doctor: CurrentDoctor, db: DB):
    xray = get_owned_xray(db, xray_id, doctor.id)
    path = settings.upload_dir / xray.file_path
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image file missing")
    return FileResponse(path, media_type=storage.MEDIA_TYPES.get(path.suffix, "image/jpeg"))


@router.get("/{xray_id}/annotated")
def get_xray_annotated_image(xray_id: int, doctor: CurrentDoctor, db: DB):
    xray = get_owned_xray(db, xray_id, doctor.id)
    target = xray.annotated_path or xray.file_path
    path = settings.upload_dir / target
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Annotated image file missing")
    return FileResponse(path, media_type=storage.MEDIA_TYPES.get(path.suffix, "image/jpeg"))


@router.delete("/{xray_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_xray(xray_id: int, doctor: CurrentDoctor, db: DB):
    xray = get_owned_xray(db, xray_id, doctor.id)
    paths = [p for p in (xray.file_path, xray.annotated_path) if p]
    db.delete(xray)
    db.commit()
    storage.delete_files(paths)


@router.post("/{xray_id}/results", response_model=XrayOut, tags=["ai service"])
def receive_results(
    xray_id: int,
    data: AnalysisResultsIn,
    db: DB,
    x_api_key: Annotated[str | None, Header()] = None,
):
    if not settings.ai_service_key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "AI_SERVICE_KEY is not configured")
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.ai_service_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")

    xray = db.get(Xray, xray_id)
    if xray is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "X-ray not found")
    return analysis.save_results(db, xray, data.findings)
