import requests
from urllib.parse import quote

from app.core.config import Settings
from app.core.time import utc_now
from app.repositories.issuance import IssuanceRepository


class BitcoinTestnetProvider:
    """Public Esplora API: no provider account, API key or mainnet funds."""
    base_url = "https://blockstream.info/testnet/api"
    timeout = (3, 5)

    def utxos(self, address):
        response = requests.get(
            f"{self.base_url}/address/{quote(address, safe='')}/utxo",
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def get_balance(self, address):
        return sum(item["value"] for item in self.utxos(address))

    def get_unspent_outputs(self, address):
        from pycoin.coins.bitcoin.Spendable import Spendable

        transactions = {}
        spendables = []
        for item in self.utxos(address):
            tx_id = item["txid"]
            if tx_id not in transactions:
                response = requests.get(f"{self.base_url}/tx/{tx_id}", timeout=self.timeout)
                response.raise_for_status()
                transactions[tx_id] = response.json()
            output = transactions[tx_id]["vout"][item["vout"]]
            if output["scriptpubkey_address"] != address or output["value"] != item["value"]:
                raise ValueError("Provider returned an inconsistent UTXO")
            spendables.append(Spendable(
                item["value"], bytes.fromhex(output["scriptpubkey"]),
                bytes.fromhex(tx_id)[::-1], item["vout"],
            ))
        return spendables

    def broadcast_tx(self, transaction):
        response = requests.post(
            f"{self.base_url}/tx", data=transaction.as_hex(), timeout=self.timeout,
            headers={"Content-Type": "text/plain"},
        )
        response.raise_for_status()
        return response.text.strip()


class BlockchainService:
    # Fixed provider for this release's Bitcoin testnet adapter.
    base_url = BitcoinTestnetProvider.base_url

    def __init__(self, repository: IssuanceRepository, settings: Settings):
        self.repository = repository
        self.settings = settings

    def refresh(self, job):
        tx_id = job["transaction_id"]
        if job["mode"] != "bitcoin_testnet" or not tx_id:
            return
        next_check = utc_now(self.settings.confirmation_poll_seconds)
        try:
            response = requests.get(f"{self.base_url}/tx/{tx_id}", timeout=(3, 5))
            if response.status_code == 404:
                self.repository.update(
                    job["job_id"], "pending_confirmation",
                    error_code="transaction_not_observed",
                    error_message="La transaccion aun no se observa en el proveedor. No se reemitira.",
                    next_check_at=next_check,
                )
                return
            response.raise_for_status()
            transaction = response.json()
            if transaction["txid"] != tx_id or not any(
                output["scriptpubkey"] == "6a20" + job["merkle_root"]
                for output in transaction["vout"]
            ):
                self.repository.update(
                    job["job_id"], "needs_review", error_code="blockchain_proof_mismatch",
                    error_message="La transaccion consultada no contiene la raiz esperada.",
                )
                return
            confirmations = 0
            if transaction["status"]["confirmed"]:
                tip = requests.get(f"{self.base_url}/blocks/tip/height", timeout=(3, 5))
                tip.raise_for_status()
                confirmations = max(
                    0, int(tip.text) - int(transaction["status"]["block_height"]) + 1
                )
            confirmed = confirmations >= self.settings.minimum_confirmations
            self.repository.update(
                job["job_id"], "issued" if confirmed else "pending_confirmation",
                certificate={
                    "confirmations": confirmations,
                    "confirmed_at": utc_now() if confirmed else None,
                },
                next_check_at=None if confirmed else next_check,
            )
        except (requests.RequestException, ValueError, KeyError, TypeError):
            self.repository.update(
                job["job_id"], "pending_confirmation",
                error_code="blockchain_provider_unavailable",
                error_message="No se pudo comprobar la transaccion. Se volvera a consultar.",
                next_check_at=next_check,
            )
