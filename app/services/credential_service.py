import json
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote
from uuid import uuid4

from cert_tools.create_v3_certificate_template import create_v3_template
from cert_tools.instantiate_v3_certificate_batch import instantiate_assertion

from app.core.config import Settings
from app.core.time import utc_now
from app.schemas.certificates import CertificateRequest, Section


class CredentialService:
    def __init__(self, settings: Settings):
        self.settings = settings

    def prepare(self, request: CertificateRequest, section: Section | None = None) -> dict:
        # The request chooses a known template ID, never a filesystem path.
        path = Path(__file__).resolve().parents[2] / "templates" / "course-completion-v1.json"
        template = json.loads(path.read_text(encoding="utf-8"))
        identifier = str(uuid4())
        issued_on = utc_now()
        issuer_id = str(self.settings.issuer_profile_url)
        config = SimpleNamespace(
            issuer_id={"id": issuer_id, "name": self.settings.issuer_name},
            issuer_url=issuer_id,
            additional_global_fields=None,
            additional_per_recipient_fields=None,
        )
        credential = create_v3_template(config)
        credential["@context"].insert(1, template["context"])
        instantiate_assertion(credential, identifier, issued_on)
        credential["name"] = f"Certificado de aprobacion: {request.course.name}"
        course = {
            "id": f"urn:sifc:course:{quote(request.course.id, safe='')}",
            "name": request.course.name,
            "completedOn": request.course.completed_on.isoformat(),
        }
        if request.course.hours is not None:
            course["hours"] = request.course.hours
        if section is not None:
            course["section"] = {
                "id": f"urn:sifc:section:{quote(section.id, safe='')}",
                "name": section.name,
            }
        credential["credentialSubject"] = {
            "id": f"urn:sifc:student:{quote(request.student.id, safe='')}",
            "name": request.student.name,
            "course": course,
        }
        if request.result is not None:
            credential["credentialSubject"]["finalGrade"] = str(request.result.final_grade)
        return {
            "certificate_id": identifier,
            "template_version": template["version"],
            "mode": self.settings.issuance_mode,
            "issuer_id": issuer_id,
            "verification_method": self.settings.verification_method,
            "unsigned_json": credential,
            "created_at": issued_on,
        }
