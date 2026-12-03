import json

from app.core.errors import ServiceError
from app.repositories.issuance import IssuanceRepository


class ArtifactService:
    def __init__(self, repository: IssuanceRepository):
        self.repository = repository

    def get(self, certificate_id: str):
        row = self.repository.by_certificate(certificate_id)
        if row is None:
            raise ServiceError("certificate_not_found", "Certificado no encontrado.", 404)
        return row

    def document(self, certificate_id: str, stage: str):
        row = self.get(certificate_id)
        if stage == "unsigned":
            return row, json.loads(row["unsigned_json"])
        if row["status"] not in {"issued", "mock_issued"} or row["issued_json"] is None:
            raise ServiceError(
                "certificate_not_issued",
                "El certificado aun no esta emitido. Consulta el trabajo o solicita stage=unsigned.",
                409,
            )
        return row, json.loads(row["issued_json"])
