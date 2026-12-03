import hashlib

from app.core.config import Settings
from app.core.errors import ServiceError
from app.repositories.issuance import IssuanceRepository, serialize
from app.schemas.certificates import CertificateRequest, CertificateBatchRequest
from app.services.credential_service import CredentialService


class IssuanceService:
    def __init__(self, repository: IssuanceRepository, settings: Settings):
        self.repository = repository
        self.settings = settings
        self.credentials = CredentialService(settings)

    def _existing_or_validate(self, request, job_type: str):
        canonical_input = serialize(request.model_dump(mode="json"))
        digest = hashlib.sha256(canonical_input.encode("utf-8")).hexdigest()
        existing = self.repository.check_idempotency(
            self.repository.by_request(str(request.request_id)), digest
        )
        if existing:
            if existing["job_type"] != job_type:
                raise ServiceError("idempotency_conflict", "El request_id pertenece a otro tipo de solicitud.", 409)
            return existing, digest
        if self.settings.issuance_mode == "bitcoin_testnet":
            if (
                self.settings.issuer_config_path is None
                or not self.settings.issuer_config_path.is_file()
                or self.settings.issuer_profile_url.host == "example.org"
                or not self.settings.issuer_verification_method
            ):
                raise ServiceError(
                    "issuer_not_configured",
                    "Configura el perfil publico, el metodo de verificacion y el archivo privado del emisor.",
                    503,
                )
        return None, digest

    def submit(self, request: CertificateRequest):
        existing, digest = self._existing_or_validate(request, "single")
        if existing:
            return existing, False
        return self.repository.create(request, digest, self.credentials.prepare(request))

    def submit_batch(self, request: CertificateBatchRequest):
        existing, digest = self._existing_or_validate(request, "batch")
        if existing:
            return existing, False
        certificates = [
            self.credentials.prepare(
                CertificateRequest(
                    request_id=request.request_id, student=recipient.student,
                    course=request.course, result=recipient.result,
                    template_id=request.template_id,
                ),
                section=request.section,
            )
            for recipient in request.recipients
        ]
        return self.repository.create_group(
            request, digest, certificates,
            [recipient.student.id for recipient in request.recipients], "batch",
        )

    def get_batch(self, job_id: str):
        row = self.get_job(job_id)
        if row["job_type"] != "batch":
            raise ServiceError("batch_not_found", "Lote no encontrado.", 404)
        return row

    def get_job(self, job_id: str):
        row = self.repository.by_job(job_id)
        if row is None:
            raise ServiceError("job_not_found", "Trabajo no encontrado.", 404)
        return row
