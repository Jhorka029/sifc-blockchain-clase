"""Isolates cert-issuer's global configuration in one subprocess per job."""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from app.core.config import Settings
from app.core.time import utc_now
from app.db.database import Database
from app.repositories.issuance import IssuanceRepository


def persist_and_broadcast(repository, job_id, batch, chain, signed_transaction, send):
    tx_id = signed_transaction.id()
    batch.finish_batch(tx_id, chain)
    repository.update(
        job_id, "broadcasting",
        certificate={
            "transaction_id": tx_id,
            "raw_transaction": signed_transaction.as_hex(),
        },
        certificates=proof_documents(repository, job_id, batch.proof),
    )
    returned_id = send(signed_transaction)
    if returned_id != tx_id:
        raise ValueError("Unexpected transaction identifier")
    return returned_id


def proof_documents(repository, job_id, documents):
    members = repository.certificates_for_job(job_id)
    expected = {"urn:uuid:" + item["certificate_id"] for item in members}
    if len(documents) != len(members) or {item["id"] for item in documents} != expected:
        raise ValueError("Proof documents do not match the certificates in the job")
    return {
        item["id"].removeprefix("urn:uuid:"): {"issued_json": item}
        for item in documents
    }


def configuration(job, settings):
    import cert_issuer.config as issuer_config
    from cert_core import Chain

    if job["mode"] == "bitcoin_testnet":
        if settings.issuer_config_path is None or not settings.issuer_config_path.is_file():
            raise ValueError("Missing issuer configuration")
        sys.argv = [
            "cert-issuer", "-c", str(settings.issuer_config_path.resolve()),
            "--chain", "bitcoin_testnet", "--max_retry", "1",
            "--verification_method", job["verification_method"],
        ]
        config = issuer_config.get_config()
        secret = Path(config.usb_name) / config.key_file
        if not secret.is_file() or not config.issuing_address:
            raise ValueError("Missing issuer key or address")
    else:
        config = SimpleNamespace(
            chain=Chain.mockchain,
            verification_method=job["verification_method"],
            issuance_timezone="UTC",
            multiple_proofs="chained",
            context_urls=None,
            context_file_paths=None,
        )
        issuer_config.CONFIG = config
    return config


def run_job(repository: IssuanceRepository, job_id: str, settings: Settings):
    job = repository.by_job(job_id)
    if job is None or job["status"] != "preparing":
        return
    config = configuration(job, settings)
    from cert_issuer.certificate_handlers import CertificateBatchWebHandler, CertificateWebV3Handler
    from cert_issuer.merkle_tree_generator import MerkleTreeGenerator
    from cert_issuer.models import MockTransactionHandler

    batch = CertificateBatchWebHandler(
        secret_manager=None,
        certificate_handler=CertificateWebV3Handler(config),
        merkle_tree=MerkleTreeGenerator(),
        config=config,
    )
    members = repository.certificates_for_job(job_id)
    batch.set_certificates_in_batch([json.loads(item["unsigned_json"]) for item in members])
    blockchain_bytes = batch.prepare_batch()
    root = blockchain_bytes.hex()
    repository.update(
        job_id, "preparing", certificate={"merkle_root": root},
        certificates={
            item["certificate_id"]: {"target_hash": batch.merkle_tree.tree.get_leaf(index)}
            for index, item in enumerate(members)
        },
    )

    if job["mode"] == "prepare":
        repository.update(job_id, "prepared")
        return

    if job["mode"] == "mockchain":
        tx_id = MockTransactionHandler().issue_transaction(blockchain_bytes)
        batch.finish_batch(tx_id, config.chain)
        repository.update(
            job_id, "mock_issued",
            certificates=proof_documents(repository, job_id, batch.proof),
        )
        return

    from app.services.blockchain_service import BitcoinTestnetProvider
    from app.services.bitcoin_transaction import build_signed_transaction
    provider = BitcoinTestnetProvider()
    signed = build_signed_transaction(config, blockchain_bytes, provider)
    # Persist proofs and the exact signed bytes before a single network write.
    persist_and_broadcast(repository, job_id, batch, config.chain, signed, provider.broadcast_tx)
    repository.update(job_id, "pending_confirmation", next_check_at=utc_now())


def mark_problem(repository, job_id, code, message):
    row = repository.by_job(job_id)
    if row is None or row["status"] in {"prepared", "mock_issued", "issued"}:
        return
    if row["transaction_id"] and row["issued_json"]:
        repository.update(
            job_id, "pending_confirmation",
            error_code="broadcast_outcome_unknown",
            error_message="Se comprobara la transaccion guardada; no se creara otra automaticamente.",
            next_check_at=utc_now(),
        )
    elif row["status"] == "broadcasting":
        repository.update(
            job_id, "needs_review", error_code="broadcast_outcome_unknown",
            error_message="Revisar la transaccion antes de volver a emitir.",
        )
    else:
        repository.update(job_id, "failed", error_code=code, error_message=message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--job-id", required=True)
    args = parser.parse_args()
    repository = IssuanceRepository(Database(args.database))
    try:
        run_job(repository, args.job_id, Settings())
    except Exception:
        # External exceptions can include secret paths or provider credentials.
        mark_problem(
            repository, args.job_id, "issuer_failed",
            "No se pudo procesar el certificado. Revisar la configuracion del emisor y sus dependencias.",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
