from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import DB
from ..models import Doctor
from ..schemas import DoctorCreate, DoctorOut, LoginRequest, Token
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _authenticate(db, email: str, password: str) -> Doctor:
    doctor = db.scalar(select(Doctor).where(Doctor.email == email.lower()))
    if doctor is None or not verify_password(password, doctor.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return doctor


def _token_response(doctor: Doctor) -> Token:
    return Token(
        access_token=create_access_token(doctor.id),
        doctor=DoctorOut.model_validate(doctor),
    )


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(data: DoctorCreate, db: DB):
    email = data.email.lower()
    if db.scalar(select(Doctor.id).where(Doctor.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    doctor = Doctor(
        full_name=data.full_name.strip(),
        email=email,
        phone=data.phone,
        specialization=data.specialization,
        hashed_password=hash_password(data.password),
    )
    db.add(doctor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    return _token_response(doctor)


@router.post("/login", response_model=Token)
def login(data: LoginRequest, db: DB):
    return _token_response(_authenticate(db, data.email, data.password))


@router.post("/token", include_in_schema=True)
def token_for_swagger(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    """للزرار 'Authorize' في /docs بس (form-data). الفرونت يستخدم /login."""
    doctor = _authenticate(db, form.username, form.password)
    return {"access_token": create_access_token(doctor.id), "token_type": "bearer"}
