from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Doctor
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DB = Annotated[Session, Depends(get_db)]


def get_current_doctor(token: Annotated[str, Depends(oauth2_scheme)], db: DB) -> Doctor:
    doctor_id = decode_access_token(token)
    doctor = db.get(Doctor, doctor_id) if doctor_id else None
    if doctor is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return doctor


CurrentDoctor = Annotated[Doctor, Depends(get_current_doctor)]
