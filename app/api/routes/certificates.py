import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import repository_dependency, require_api_key, settings_dependency
from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository
from app.schemas.certificates import CertificateRequest, CertificateResponse, JobResponse
from app.services.artifact_service import ArtifactService
from app.services.issuance_service import IssuanceService

router = APIRouter(prefix="/api/v1", tags=["certificates"], dependencies=[Depends(require_api_key)])


def job_response(row: dict) -> JobResponse:
    certificate_id = row["certificate_id"]
    job_id = row["job_id"]
    return JobResponse(
        **{key: row[key] for key in JobResponse.model_fields
           if key in row and key not in {"is_test", "blockchain_anchored", "certificate_id"}},
        certificate_id=certificate_id if row["job_type"] == "single" else None,
        is_test=True,  # This first release supports preparation and test networks only.
        blockchain_anchored=row["status"] == "issued",
        certificate_url=f"/api/v1/certificates/{certificate_id}" if row["job_type"] == "single" else None,
        status_url=f"/api/v1/issuance-jobs/{job_id}",
        batch_url=f"/api/v1/certificate-batches/{job_id}" if row["job_type"] == "batch" else None,
    )


@router.post("/certificates", response_model=JobResponse, status_code=202)
def create_certificate(
    payload: CertificateRequest,
    response: Response,
    repository: IssuanceRepository = Depends(repository_dependency),
    settings: Settings = Depends(settings_dependency),
):
    """Registra un trabajo persistente. El mismo request_id nunca crea otro trabajo."""
    row, created = IssuanceService(repository, settings).submit(payload)
    response.status_code = 202 if created else 200
    response.headers["Location"] = f"/api/v1/issuance-jobs/{row['job_id']}"
    response.headers["Cache-Control"] = "no-store"
    return job_response(row)


@router.get("/issuance-jobs/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    repository: IssuanceRepository = Depends(repository_dependency),
    settings: Settings = Depends(settings_dependency),
):
    return job_response(IssuanceService(repository, settings).get_job(str(job_id)))


@router.post("/issuance-jobs/{job_id}/retry", response_model=JobResponse, status_code=202)
def retry_before_broadcast(job_id: UUID, repository: IssuanceRepository = Depends(repository_dependency)):
    """Explicit retry only if no signed transaction or issued proof ever existed."""
    return job_response(repository.retry_before_broadcast(str(job_id)))


@router.get("/certificates/{certificate_id}", response_model=CertificateResponse)
def get_certificate(
    certificate_id: UUID,
    repository: IssuanceRepository = Depends(repository_dependency),
):
    row = ArtifactService(repository).get(str(certificate_id))
    available = row["status"] in {"issued", "mock_issued"} and row["issued_json"] is not None
    base = f"/api/v1/certificates/{certificate_id}/document"
    return CertificateResponse(
        **{key: row[key] for key in (
            "certificate_id", "status", "mode", "template_id", "template_version",
            "issuer_id", "target_hash", "merkle_root", "transaction_id",
            "confirmations", "confirmed_at",
        )},
        is_test=True,
        blockchain_anchored=row["status"] == "issued",
        unsigned_document_url=f"{base}?stage=unsigned",
        issued_document_url=f"{base}?stage=issued" if available else None,
        credential=json.loads(row["issued_json"] if available else row["unsigned_json"]),
    )


@router.get("/certificates/{certificate_id}/document")
def get_document(
    certificate_id: UUID,
    stage: Literal["unsigned", "issued"] = Query(default="issued"),
    repository: IssuanceRepository = Depends(repository_dependency),
):
    """Descarga el JSON-LD. Las pruebas mockchain se identifican en las cabeceras."""
    row, document = ArtifactService(repository).document(str(certificate_id), stage)
    return JSONResponse(
        document,
        media_type="application/ld+json",
        headers={
            "Content-Disposition": f'attachment; filename="{certificate_id}.{stage}.json"',
            "Cache-Control": "no-store",
            "X-Certificate-Status": row["status"],
            "X-Issuance-Mode": row["mode"],
            "X-Blockchain-Anchored": str(row["status"] == "issued").lower(),
        },
    )
