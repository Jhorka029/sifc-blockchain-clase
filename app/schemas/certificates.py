from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

IssuanceMode = Literal["prepare", "mockchain", "bitcoin_testnet"]
JobStatus = Literal[
    "queued", "preparing", "prepared", "broadcasting", "pending_confirmation",
    "mock_issued", "issued", "failed", "needs_review",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Student(StrictModel):
    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)


class Course(StrictModel):
    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=300)
    hours: int | None = Field(default=None, gt=0, le=10000, strict=True)
    completed_on: date


class AcademicResult(StrictModel):
    final_grade: float = Field(ge=0, le=20, allow_inf_nan=False)


class CertificateRequest(StrictModel):
    request_id: UUID
    student: Student
    course: Course
    result: AcademicResult | None = None
    template_id: Literal["course-completion-v1"] = "course-completion-v1"


class Section(StrictModel):
    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)


class BatchRecipient(StrictModel):
    student: Student
    result: AcademicResult | None = None


class CertificateBatchRequest(StrictModel):
    request_id: UUID
    course: Course
    section: Section
    recipients: list[BatchRecipient] = Field(min_length=1, max_length=500)
    template_id: Literal["course-completion-v1"] = "course-completion-v1"

    @model_validator(mode="after")
    def unique_students(self):
        identifiers = [item.student.id for item in self.recipients]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("No se permite repetir student.id dentro del lote.")
        self.recipients.sort(key=lambda item: item.student.id)
        return self


class JobResponse(BaseModel):
    job_id: UUID
    request_id: UUID
    certificate_id: UUID | None
    status: JobStatus
    mode: IssuanceMode
    is_test: bool
    blockchain_anchored: bool
    transaction_id: str | None
    confirmations: int
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    certificate_url: str | None
    status_url: str
    job_type: Literal["single", "batch"]
    certificate_count: int
    batch_url: str | None


class BatchCertificateResponse(BaseModel):
    student_id: str
    certificate_id: UUID
    certificate_url: str
    unsigned_document_url: str
    issued_document_url: str | None


class CertificateBatchResponse(BaseModel):
    job_id: UUID
    request_id: UUID
    status: JobStatus
    mode: IssuanceMode
    is_test: bool
    blockchain_anchored: bool
    course: Course
    section: Section
    certificate_count: int
    merkle_root: str | None
    transaction_id: str | None
    confirmations: int
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    status_url: str
    batch_url: str
    certificates: list[BatchCertificateResponse]


class CertificateResponse(BaseModel):
    certificate_id: UUID
    status: JobStatus
    mode: IssuanceMode
    is_test: bool
    blockchain_anchored: bool
    template_id: str
    template_version: str
    issuer_id: str
    target_hash: str | None
    merkle_root: str | None
    transaction_id: str | None
    confirmations: int
    confirmed_at: datetime | None
    unsigned_document_url: str
    issued_document_url: str | None
    credential: dict[str, Any]
