BEGIN IMMEDIATE;

ALTER TABLE issuance_jobs ADD COLUMN job_type TEXT NOT NULL DEFAULT 'single'
    CHECK (job_type IN ('single', 'batch'));

CREATE TABLE issuance_job_certificates (
    job_id TEXT NOT NULL REFERENCES issuance_jobs(job_id),
    certificate_id TEXT NOT NULL UNIQUE REFERENCES certificates(certificate_id),
    position INTEGER NOT NULL CHECK (position >= 0),
    student_id TEXT NOT NULL,
    PRIMARY KEY (job_id, position),
    UNIQUE (job_id, student_id)
);

INSERT INTO issuance_job_certificates (job_id, certificate_id, position, student_id)
SELECT job_id, certificate_id, 0, json_extract(input_json, '$.student.id')
FROM issuance_jobs;

PRAGMA user_version = 2;
COMMIT;
