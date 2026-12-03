import os
import subprocess
import sys
import time
from pathlib import Path
from threading import Event

from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository
from app.services.issuer_runner import mark_problem


class BlockcertsIssuerService:
    def __init__(self, repository: IssuanceRepository, settings: Settings):
        self.repository = repository
        self.settings = settings

    def process(self, job_id: str, stop: Event):
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if self.settings.issuer_config_path:
            env["ISSUER_CONFIG_PATH"] = str(self.settings.issuer_config_path.resolve())
        process = subprocess.Popen(
            [
                sys.executable, "-m", "app.services.issuer_runner",
                "--database", str(self.repository.database.path.resolve()),
                "--job-id", job_id,
            ],
            cwd=Path(__file__).resolve().parents[2],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + self.settings.issuer_timeout_seconds
        try:
            while process.poll() is None:
                if stop.wait(0.2) or time.monotonic() >= deadline:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                    mark_problem(
                        self.repository, job_id, "issuer_interrupted",
                        "Procesamiento interrumpido o tiempo limite excedido.",
                    )
                    return
            if process.returncode:
                mark_problem(
                    self.repository, job_id, "issuer_failed",
                    "El proceso del emisor no pudo finalizar.",
                )
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
