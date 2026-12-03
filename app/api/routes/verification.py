from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.api.dependencies import repository_dependency, require_api_key, settings_dependency
from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository
from app.services.artifact_service import ArtifactService
from app.services.verification_service import verify_credential

router = APIRouter(prefix="/api/v1/certificates", tags=["verification"], dependencies=[Depends(require_api_key)])


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    credential: dict | None = None


@router.post("/{certificate_id}/verify")
def verify(certificate_id: UUID, payload: VerificationRequest,
           repository: IssuanceRepository = Depends(repository_dependency),
           settings: Settings = Depends(settings_dependency)):
    row = ArtifactService(repository).get(str(certificate_id))
    return verify_credential(row, settings, payload.credential)
