import json
from uuid import uuid4

from app.core.errors import ServiceError
from app.core.time import utc_now
from app.db.database import Database

JOINED_SELECT = """
SELECT j.*, c.certificate_id AS member_certificate_id, m.student_id, m.position,
       (SELECT count(*) FROM issuance_job_certificates WHERE job_id = j.job_id) AS certificate_count,
       c.mode, c.template_id, c.template_version, c.issuer_id,
       c.verification_method, c.unsigned_json, c.issued_json, c.target_hash,
       c.merkle_root, c.transaction_id, c.raw_transaction, c.confirmations,
       c.confirmed_at
FROM issuance_jobs j
JOIN issuance_job_certificates m ON m.job_id = j.job_id
JOIN certificates c ON c.certificate_id = m.certificate_id
"""


def serialize(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class IssuanceRepository:
    def __init__(self, database: Database):
        self.database = database

    def retry_before_broadcast(self, job_id: str):
        with self.database.transaction() as connection:
            job = connection.execute("SELECT status FROM issuance_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if job is None:
                raise ServiceError("job_not_found", "Trabajo no encontrado.", 404)
            unsafe = connection.execute("""
                SELECT 1 FROM certificates c JOIN issuance_job_certificates m
                ON m.certificate_id = c.certificate_id WHERE m.job_id = ?
                AND (c.transaction_id IS NOT NULL OR c.raw_transaction IS NOT NULL OR c.issued_json IS NOT NULL)
            """, (job_id,)).fetchone()
            if job["status"] != "failed" or unsafe:
                raise ServiceError("retry_not_safe", "Solo se reintentan fallos anteriores a cualquier transaccion firmada o prueba emitida.", 409)
            connection.execute("""
                UPDATE issuance_jobs SET status = 'queued', error_code = NULL,
                error_message = NULL, next_check_at = NULL, updated_at = ? WHERE job_id = ?
            """, (utc_now(), job_id))
        return self.by_job(job_id)

    def _find(self, clause: str, value: str):
        # Clauses are internal constants, never supplied by the API caller.
        with self.database.connect() as connection:
            row = connection.execute(JOINED_SELECT + clause, (value,)).fetchone()
            return self._member(row) if row else None

    @staticmethod
    def _member(row):
        value = dict(row)
        value["certificate_id"] = value.pop("member_certificate_id")
        return value

    def by_request(self, request_id: str):
        return self._find(" WHERE j.request_id = ? AND m.position = 0", request_id)

    def by_job(self, job_id: str):
        return self._find(" WHERE j.job_id = ? AND m.position = 0", job_id)

    def by_certificate(self, certificate_id: str):
        return self._find(" WHERE c.certificate_id = ?", certificate_id)

    def certificates_for_job(self, job_id: str):
        with self.database.connect() as connection:
            rows = connection.execute(
                JOINED_SELECT + " WHERE j.job_id = ? ORDER BY m.position", (job_id,)
            ).fetchall()
            return [self._member(row) for row in rows]

    @staticmethod
    def check_idempotency(row, input_hash: str):
        if row and row["input_hash"] != input_hash:
            raise ServiceError(
                "idempotency_conflict",
                "El request_id ya se utilizo con datos diferentes.",
                409,
            )
        return row

    def create(self, request, input_hash: str, certificate: dict):
        return self.create_group(request, input_hash, [certificate], [request.student.id], "single")

    def create_group(self, request, input_hash: str, certificates: list[dict],
                     student_ids: list[str], job_type: str):
        if not certificates or len(certificates) != len(student_ids):
            raise ValueError("Invalid certificate group")
        request_id = str(request.request_id)
        with self.database.transaction() as connection:
            existing = connection.execute(
                JOINED_SELECT + " WHERE j.request_id = ? AND m.position = 0", (request_id,)
            ).fetchone()
            if existing:
                row = self.check_idempotency(self._member(existing), input_hash)
                if row["job_type"] != job_type:
                    raise ServiceError("idempotency_conflict", "El request_id pertenece a otro tipo de solicitud.", 409)
                return row, False
            now = certificates[0]["created_at"]
            for certificate in certificates:
                connection.execute(
                    """INSERT INTO certificates (
                        certificate_id, template_id, template_version, mode, issuer_id,
                        verification_method, unsigned_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        certificate["certificate_id"], request.template_id,
                        certificate["template_version"], certificate["mode"],
                        certificate["issuer_id"], certificate["verification_method"],
                        serialize(certificate["unsigned_json"]), certificate["created_at"],
                    ),
                )
            job_id = str(uuid4())
            # Retain the v1 certificate_id as the first member for migration
            # compatibility; issuance_job_certificates is the full membership.
            connection.execute(
                """INSERT INTO issuance_jobs (
                    job_id, request_id, certificate_id, input_json, input_hash,
                    status, created_at, updated_at, job_type
                ) VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?)""",
                (
                    job_id, request_id, certificates[0]["certificate_id"],
                    serialize(request.model_dump(mode="json")), input_hash, now, now, job_type,
                ),
            )
            connection.executemany(
                """INSERT INTO issuance_job_certificates
                   (job_id, certificate_id, position, student_id) VALUES (?, ?, ?, ?)""",
                [(job_id, certificate["certificate_id"], position, student_ids[position])
                 for position, certificate in enumerate(certificates)],
            )
        return self.by_job(job_id), True

    def claim_next(self):
        with self.database.transaction() as connection:
            row = connection.execute(
                "SELECT job_id FROM issuance_jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1"
            ).fetchone()
            if not row:
                return None
            connection.execute(
                """UPDATE issuance_jobs SET status = 'preparing',
                   attempt_count = attempt_count + 1, updated_at = ? WHERE job_id = ?""",
                (utc_now(), row["job_id"]),
            )
        return self.by_job(row["job_id"])

    def update(self, job_id: str, status: str, *, certificate: dict | None = None,
               error_code: str | None = None, error_message: str | None = None,
               next_check_at: str | None = None,
               certificates: dict[str, dict] | None = None):
        allowed = {
            "issued_json", "target_hash", "merkle_root", "transaction_id",
            "raw_transaction", "confirmations", "confirmed_at",
        }
        fields = certificate or {}
        members = certificates or {}
        if not set(fields) <= allowed or any(not set(item) <= allowed for item in members.values()):
            raise ValueError("Invalid certificate fields")
        with self.database.transaction() as connection:
            identifiers = {
                row[0] for row in connection.execute(
                    "SELECT certificate_id FROM issuance_job_certificates WHERE job_id = ?", (job_id,)
                )
            }
            if not set(members) <= identifiers:
                raise ValueError("Certificate does not belong to job")
            if fields:
                assignments = ", ".join(f"{key} = ?" for key in fields)
                values = [
                    serialize(value) if key == "issued_json" else value
                    for key, value in fields.items()
                ]
                connection.execute(
                    f"""UPDATE certificates SET {assignments}
                        WHERE certificate_id IN (
                            SELECT certificate_id FROM issuance_job_certificates WHERE job_id = ?
                        )""",
                    (*values, job_id),
                )
            for identifier, item in members.items():
                if not item:
                    continue
                assignments = ", ".join(f"{key} = ?" for key in item)
                values = [serialize(value) if key == "issued_json" else value
                          for key, value in item.items()]
                connection.execute(
                    f"UPDATE certificates SET {assignments} WHERE certificate_id = ?",
                    (*values, identifier),
                )
            connection.execute(
                """UPDATE issuance_jobs SET status = ?, error_code = ?, error_message = ?,
                   next_check_at = ?, updated_at = ? WHERE job_id = ?""",
                (status, error_code, error_message, next_check_at, utc_now(), job_id),
            )

    def recover(self):
        """Only called while holding the exclusive worker file lock."""
        with self.database.transaction() as connection:
            connection.execute(
                """UPDATE issuance_jobs SET status = 'queued', updated_at = ?
                   WHERE status = 'preparing'""", (utc_now(),)
            )
            connection.execute(
                """UPDATE issuance_jobs SET status = 'pending_confirmation',
                   next_check_at = NULL, updated_at = ?
                   WHERE status = 'broadcasting' AND certificate_id IN (
                       SELECT certificate_id FROM certificates
                       WHERE transaction_id IS NOT NULL AND issued_json IS NOT NULL
                   )""", (utc_now(),)
            )
            connection.execute(
                """UPDATE issuance_jobs SET status = 'needs_review',
                   error_code = 'broadcast_outcome_unknown',
                   error_message = 'No se puede reemitir automaticamente: revisar la transaccion.',
                   updated_at = ? WHERE status = 'broadcasting'""", (utc_now(),)
            )

    def pending_due(self):
        with self.database.connect() as connection:
            row = connection.execute(
                JOINED_SELECT + """ WHERE j.status = 'pending_confirmation' AND m.position = 0
                AND (j.next_check_at IS NULL OR j.next_check_at <= ?)
                ORDER BY COALESCE(j.next_check_at, j.created_at) LIMIT 1""",
                (utc_now(),),
            ).fetchone()
            return self._member(row) if row else None
