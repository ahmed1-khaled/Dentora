from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from ..deps import DB, CurrentDoctor
from ..models import Patient
from ..schemas import PatientCreate, PatientOut, PatientUpdate
from ..services.storage import delete_files

router = APIRouter(prefix="/api/patients", tags=["patients"])


def get_owned_patient(db, patient_id: int, doctor_id: int) -> Patient:
    """404 (مش 403) لو المريض بتاع دكتور تاني - عشان منكشفش إنه موجود أصلًا."""
    patient = db.scalar(
        select(Patient).where(Patient.id == patient_id, Patient.doctor_id == doctor_id)
    )
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient not found")
    return patient


@router.get("", response_model=list[PatientOut])
def list_patients(
    doctor: CurrentDoctor,
    db: DB,
    q: str | None = Query(None, description="search by name"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    stmt = select(Patient).where(Patient.doctor_id == doctor.id)
    if q:
        stmt = stmt.where(Patient.name.ilike(f"%{q}%"))
    return db.scalars(stmt.order_by(Patient.id.desc()).offset(skip).limit(limit)).all()


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(data: PatientCreate, doctor: CurrentDoctor, db: DB):
    patient = Patient(doctor_id=doctor.id, **data.model_dump())
    db.add(patient)
    db.commit()
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, doctor: CurrentDoctor, db: DB):
    return get_owned_patient(db, patient_id, doctor.id)


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: int, data: PatientUpdate, doctor: CurrentDoctor, db: DB):
    patient = get_owned_patient(db, patient_id, doctor.id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(patient, key, value)
    db.commit()
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(patient_id: int, doctor: CurrentDoctor, db: DB):
    patient = get_owned_patient(db, patient_id, doctor.id)
    files = [
        p
        for x in patient.xrays
        for p in (x.file_path, x.annotated_path)
        if p
    ]
    db.delete(patient)  # بيمسح الأشعة والنتايج والتقارير (cascade)
    db.commit()
    delete_files(files)
