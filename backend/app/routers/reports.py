from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from ..deps import DB, CurrentDoctor
from ..models import Patient, Report, Xray
from ..schemas import ReportDetail, ReportOut, ReportUpdate

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _report_load_options():
    return (
        joinedload(Report.xray).joinedload(Xray.patient),
        joinedload(Report.xray).selectinload(Xray.findings),
    )


def get_owned_report(db, report_id: int, doctor_id: int) -> Report:
    report = db.scalar(
        select(Report)
        .options(*_report_load_options())
        .where(Report.id == report_id, Report.doctor_id == doctor_id)
    )
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")
    return report


@router.get("", response_model=list[ReportOut])
def list_reports(
    doctor: CurrentDoctor,
    db: DB,
    q: str | None = Query(None, description="search by patient name"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    stmt = select(Report).options(*_report_load_options()).where(Report.doctor_id == doctor.id)
    if q:
        stmt = (
            stmt.join(Xray, Report.xray_id == Xray.id)
            .join(Patient, Xray.patient_id == Patient.id)
            .where(Patient.name.ilike(f"%{q}%"))
        )
    return db.scalars(stmt.order_by(Report.id.desc()).offset(skip).limit(limit)).all()


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(report_id: int, doctor: CurrentDoctor, db: DB):
    return get_owned_report(db, report_id, doctor.id)


@router.patch("/{report_id}", response_model=ReportDetail)
def update_report_notes(report_id: int, data: ReportUpdate, doctor: CurrentDoctor, db: DB):
    report = get_owned_report(db, report_id, doctor.id)
    report.notes = data.notes
    db.commit()
    return report
