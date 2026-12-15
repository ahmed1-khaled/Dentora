from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

XrayType = Literal["Panoramic", "Periapical", "Bitewing"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _check_bcrypt_len(v: str) -> str:
    # bcrypt بيقبل 72 byte بس
    if len(v.encode()) > 72:
        raise ValueError("Password is too long (max 72 bytes)")
    return v


# ---------- Auth / Doctor ----------
class DoctorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
    phone: str | None = Field(default=None, max_length=30)
    specialization: str = Field(default="General Dentist", max_length=80)

    _pw = field_validator("password")(_check_bcrypt_len)


class DoctorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    specialization: str | None = Field(default=None, max_length=80)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)

    _pw = field_validator("new_password")(_check_bcrypt_len)


class DoctorOut(ORM):
    id: int
    full_name: str
    email: EmailStr
    phone: str | None
    specialization: str
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    doctor: DoctorOut


# ---------- Patients ----------
class PatientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    age: int | None = Field(default=None, ge=0, le=130)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)


class PatientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    age: int | None = Field(default=None, ge=0, le=130)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)


class PatientOut(ORM):
    id: int
    name: str
    age: int | None
    email: str | None
    phone: str | None
    created_at: datetime


# ---------- Findings / Analysis ----------
class FindingIn(BaseModel):
    name: str = Field(max_length=120)
    confidence: float = Field(ge=0, le=100)
    description: str | None = None
    status: str = "Detected"


class FindingOut(ORM, FindingIn):
    id: int


class AnalysisResultsIn(BaseModel):
    """الـ payload اللي موديل الـ AI بيرجّعه / بيبعته."""

    findings: list[FindingIn]


# ---------- X-rays ----------
class XrayOut(ORM):
    id: int
    patient_id: int
    patient_name: str
    xray_type: str
    original_filename: str
    status: str
    image_url: str
    annotated_image_url: str | None = None
    report_id: int | None
    created_at: datetime
    findings: list[FindingOut]


# ---------- Reports ----------
class ReportOut(ORM):
    id: int
    xray_id: int
    patient_id: int
    patient_name: str
    xray_type: str
    status: str
    created_at: datetime


class ReportDetail(ReportOut):
    notes: str | None
    image_url: str
    annotated_image_url: str | None = None
    findings: list[FindingOut]


class ReportUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=5000)


# ---------- Dashboard ----------
class RecentActivity(BaseModel):
    xray_id: int
    patient_name: str
    xray_type: str
    status: str
    created_at: datetime


class DashboardStats(BaseModel):
    total_patients: int
    total_xrays: int
    xrays_analyzed: int
    reports_generated: int
    recent_activity: list[RecentActivity]
