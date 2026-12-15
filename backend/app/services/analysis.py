import logging

from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from ..models import Finding, Report, Xray
from ..schemas import FindingIn
from . import ai_service

logger = logging.getLogger("dentora")


def save_results(
    db: Session,
    xray: Xray,
    findings: list[FindingIn],
    annotated_path: str | None = None,
) -> Xray:
    """Persist AI analysis findings, optional annotated preview, and auto-create Report."""
    xray.findings.clear()
    for f in findings:
        xray.findings.append(Finding(**f.model_dump()))
    if annotated_path is not None:
        xray.annotated_path = annotated_path
    xray.status = "completed"
    if xray.report is None:
        xray.report = Report(doctor_id=xray.doctor_id, status="Completed")
    db.commit()
    return xray


def run_analysis(xray_id: int) -> None:
    """Background analysis task executed after an X-ray upload."""
    db = SessionLocal()
    try:
        xray = db.get(Xray, xray_id)
        if xray is None:
            return
        try:
            findings, annotated_path = ai_service.analyze_xray(
                settings.upload_dir / xray.file_path,
                xray.xray_type,
            )
            save_results(db, xray, findings, annotated_path=annotated_path)
        except Exception:
            logger.exception("AI analysis failed for xray %s", xray_id)
            db.rollback()
            xray = db.get(Xray, xray_id)
            if xray is not None:
                xray.status = "failed"
                db.commit()
    finally:
        db.close()
