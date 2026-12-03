import logging
import os
from pathlib import Path
from threading import Event, Thread

from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository
from app.services.blockcerts_issuer_service import BlockcertsIssuerService
from app.services.blockchain_service import BlockchainService
from app.services.issuer_runner import mark_problem

logger = logging.getLogger(__name__)


class WorkerLock:
    """OS lock is released on process death; no stale lease can trigger duplicate issuance."""
    def __init__(self, path: Path):
        self.path = path
        self.file = None

    def acquire(self):
        self.file = self.path.open("a+b")
        self.file.seek(0, 2)
        if self.file.tell() == 0:
            self.file.write(b"0")
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            self.file.close()
            self.file = None
            return False

    def release(self):
        if self.file:
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
            self.file.close()
            self.file = None


class IssuanceWorker:
    def __init__(self, repository: IssuanceRepository, settings: Settings):
        self.repository = repository
        self.settings = settings
        self.stop_event = Event()
        self.lock = WorkerLock(repository.database.path.with_suffix(".worker.lock"))
        self.thread = None

    def start(self):
        if not self.settings.worker_enabled or not self.lock.acquire():
            return
        try:
            self.repository.recover()
            self.thread = Thread(target=self.run, name="blockcerts-worker", daemon=True)
            self.thread.start()
        except BaseException:
            self.lock.release()
            raise

    def run(self):
        issuer = BlockcertsIssuerService(self.repository, self.settings)
        blockchain = BlockchainService(self.repository, self.settings)
        try:
            while not self.stop_event.is_set():
                try:
                    pending = self.repository.pending_due()
                    if pending:
                        blockchain.refresh(pending)
                    if self.stop_event.is_set():
                        break
                    job = self.repository.claim_next()
                    if job:
                        try:
                            issuer.process(job["job_id"], self.stop_event)
                        except Exception:
                            mark_problem(
                                self.repository, job["job_id"], "worker_execution_failed",
                                "No se pudo ejecutar el proceso del emisor.",
                            )
                except Exception as exc:
                    # No request payloads or external exception strings in logs.
                    logger.error("Worker cycle failed (%s)", type(exc).__name__)
                self.stop_event.wait(self.settings.worker_poll_seconds)
        finally:
            self.lock.release()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=25)
            if self.thread.is_alive():
                raise RuntimeError("El worker no se detuvo dentro del tiempo esperado.")
