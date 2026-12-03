import json

from fastapi import APIRouter, Depends

from app.api.dependencies import repository_dependency, require_api_key, settings_dependency
from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"], dependencies=[Depends(require_api_key)])


@router.get("")
def dashboard(
    repository: IssuanceRepository = Depends(repository_dependency),
    settings: Settings = Depends(settings_dependency),
):
    with repository.database.connect() as connection:
        counts = connection.execute("""
            SELECT j.status, count(*) AS count FROM certificates c
            JOIN issuance_job_certificates m ON m.certificate_id = c.certificate_id
            JOIN issuance_jobs j ON j.job_id = m.job_id GROUP BY j.status
        """).fetchall()
        rows = connection.execute("""
            SELECT c.certificate_id, c.unsigned_json, c.mode, c.created_at,
                   c.transaction_id, c.confirmations, j.job_id, j.status
            FROM certificates c
            JOIN issuance_job_certificates m ON m.certificate_id = c.certificate_id
            JOIN issuance_jobs j ON j.job_id = m.job_id
            ORDER BY c.created_at DESC, c.certificate_id LIMIT 100
        """).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        subject = json.loads(item.pop("unsigned_json"))["credentialSubject"]
        item.update(student=subject["name"], course=subject["course"]["name"])
        items.append(item)
    return {
        "mode": settings.issuance_mode,
        "worker_enabled": settings.worker_enabled,
        "counts": {row["status"]: row["count"] for row in counts},
        "certificates": items,
        "limit": 100,
    }
