import json
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import repository_dependency, require_api_key, settings_dependency
from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository
from app.schemas.certificates import CertificateBatchRequest, CertificateBatchResponse
from app.services.issuance_service import IssuanceService

router = APIRouter(
    prefix="/api/v1/certificate-batches", tags=["certificate batches"],
    dependencies=[Depends(require_api_key)],
)


def batch_response(row, repository):
    # Read the members in one SQLite snapshot, including their shared job state.
    members = repository.certificates_for_job(row["job_id"])
    row = members[0]
    request = json.loads(row["input_json"])
    certificates = []
    for member in members:
        base = f"/api/v1/certificates/{member['certificate_id']}"
        available = member["status"] in {"issued", "mock_issued"} and member["issued_json"] is not None
        certificates.append({
            "student_id": member["student_id"],
            "certificate_id": member["certificate_id"],
            "certificate_url": base,
            "unsigned_document_url": base + "/document?stage=unsigned",
            "issued_document_url": base + "/document?stage=issued" if available else None,
        })
    return CertificateBatchResponse(
        **{key: row[key] for key in (
            "job_id", "request_id", "status", "mode", "certificate_count",
            "merkle_root", "transaction_id", "confirmations", "error_code",
            "error_message", "created_at", "updated_at",
        )},
        is_test=True,
        blockchain_anchored=row["status"] == "issued",
        course=request["course"],
        section=request["section"],
        status_url=f"/api/v1/issuance-jobs/{row['job_id']}",
        batch_url=f"/api/v1/certificate-batches/{row['job_id']}",
        certificates=certificates,
    )


@router.post("", response_model=CertificateBatchResponse, status_code=202)
def create_batch(
    payload: CertificateBatchRequest,
    response: Response,
    repository: IssuanceRepository = Depends(repository_dependency),
    settings: Settings = Depends(settings_dependency),
):
    """Un lote por sección; todos sus certificados comparten una emisión."""
    row, created = IssuanceService(repository, settings).submit_batch(payload)
    response.status_code = 202 if created else 200
    response.headers["Location"] = f"/api/v1/issuance-jobs/{row['job_id']}"
    return batch_response(row, repository)


@router.get("/{job_id}", response_model=CertificateBatchResponse)
def get_batch(
    job_id: UUID,
    repository: IssuanceRepository = Depends(repository_dependency),
    settings: Settings = Depends(settings_dependency),
):
    row = IssuanceService(repository, settings).get_batch(str(job_id))
    return batch_response(row, repository)
