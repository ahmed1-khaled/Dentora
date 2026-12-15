from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, CurrentDoctor
from ..models import Doctor
from ..schemas import DoctorOut, DoctorUpdate, PasswordChange
from ..security import hash_password, verify_password

router = APIRouter(prefix="/api/doctors", tags=["doctor profile"])


@router.get("/me", response_model=DoctorOut)
def get_me(doctor: CurrentDoctor):
    return doctor


@router.put("/me", response_model=DoctorOut)
def update_me(data: DoctorUpdate, doctor: CurrentDoctor, db: DB):
    updates = data.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].lower()
        taken = db.scalar(
            select(Doctor.id).where(Doctor.email == updates["email"], Doctor.id != doctor.id)
        )
        if taken:
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    for key, value in updates.items():
        if value is not None:
            setattr(doctor, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    return doctor


@router.post("/me/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, doctor: CurrentDoctor, db: DB):
    if not verify_password(data.current_password, doctor.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    doctor.hashed_password = hash_password(data.new_password)
    db.commit()
