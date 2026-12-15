from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from ..deps import DB, CurrentDoctor
from ..models import Patient, Report, Xray
from ..schemas import DashboardStats, RecentActivity

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def stats(doctor: CurrentDoctor, db: DB):
    def count(model, *conds):
        return db.scalar(select(func.count()).select_from(model).where(*conds)) or 0

    recent = db.scalars(
        select(Xray)
        .options(joinedload(Xray.patient))
        .where(Xray.doctor_id == doctor.id)
        .order_by(Xray.id.desc())
        .limit(5)
    ).all()

    return DashboardStats(
        total_patients=count(Patient, Patient.doctor_id == doctor.id),
        total_xrays=count(Xray, Xray.doctor_id == doctor.id),
        xrays_analyzed=count(Xray, Xray.doctor_id == doctor.id, Xray.status == "completed"),
        reports_generated=count(Report, Report.doctor_id == doctor.id),
        recent_activity=[
            RecentActivity(
                xray_id=x.id,
                patient_name=x.patient_name,
                xray_type=x.xray_type,
                status=x.status,
                created_at=x.created_at,
            )
            for x in recent
        ],
    )
