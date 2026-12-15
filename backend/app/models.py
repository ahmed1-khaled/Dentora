from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Doctor(Base):
    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    specialization: Mapped[str] = mapped_column(String(80), default="General Dentist")
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    patients: Mapped[list["Patient"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    age: Mapped[int | None] = mapped_column(Integer)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    doctor: Mapped[Doctor] = relationship(back_populates="patients")
    xrays: Mapped[list["Xray"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class Xray(Base):
    __tablename__ = "xrays"

    id: Mapped[int] = mapped_column(primary_key=True)
    # doctor_id متكرر هنا عمدًا: بيخلّي كل query تتفلتر بالدكتور مباشرة
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    xray_type: Mapped[str] = mapped_column(String(30))
    file_path: Mapped[str] = mapped_column(String(500))  # relative to UPLOAD_DIR
    annotated_path: Mapped[str | None] = mapped_column(String(500), default=None)
    original_filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|completed|failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    patient: Mapped[Patient] = relationship(back_populates="xrays")
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="xray", cascade="all, delete-orphan", order_by="Finding.id"
    )
    report: Mapped["Report | None"] = relationship(
        back_populates="xray", cascade="all, delete-orphan", uselist=False
    )

    @property
    def patient_name(self) -> str:
        return self.patient.name

    @property
    def image_url(self) -> str:
        return f"/api/xrays/{self.id}/image"

    @property
    def annotated_image_url(self) -> str | None:
        return f"/api/xrays/{self.id}/annotated" if self.annotated_path else None

    @property
    def report_id(self) -> int | None:
        return self.report.id if self.report else None


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(primary_key=True)
    xray_id: Mapped[int] = mapped_column(ForeignKey("xrays.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    confidence: Mapped[float] = mapped_column(Float)  # 0-100
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="Detected")

    xray: Mapped[Xray] = relationship(back_populates="findings")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    xray_id: Mapped[int] = mapped_column(ForeignKey("xrays.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="Completed")
    notes: Mapped[str | None] = mapped_column(Text)  # ملاحظات الدكتور
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    xray: Mapped[Xray] = relationship(back_populates="report")

    @property
    def patient_id(self) -> int:
        return self.xray.patient_id

    @property
    def patient_name(self) -> str:
        return self.xray.patient.name

    @property
    def xray_type(self) -> str:
        return self.xray.xray_type

    @property
    def image_url(self) -> str:
        return self.xray.image_url

    @property
    def annotated_image_url(self) -> str | None:
        return self.xray.annotated_image_url

    @property
    def findings(self) -> list[Finding]:
        return self.xray.findings
