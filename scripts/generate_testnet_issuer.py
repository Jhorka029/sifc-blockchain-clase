"""Generate local testnet-only secrets without printing private material."""
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from pycoin.symbols.xtn import network

ROOT = Path(__file__).resolve().parents[1]
NAME = "Unidad de Formación Continua - Universidad Nacional de San Martín"
WEBSITE = "https://sifc.solanoafk.com/"
PROFILE_URL = WEBSITE + "blockcerts/issuer-testnet.json"


def main():
    secret_path = ROOT / "secrets" / "issuer.wif"
    environment_path = ROOT / ".env"
    issuer_config_path = ROOT / "config" / "issuer.ini"
    public_path = ROOT / "config" / "issuer-profile.testnet.json"
    metadata_path = ROOT / "config" / "issuer-public.testnet.json"
    paths = [secret_path, environment_path, issuer_config_path, public_path, metadata_path]
    if any(path.exists() for path in paths):
        raise SystemExit("La configuracion ya existe. No se reemplazaran claves ni archivos.")

    # Cryptographic entropy; no fixed seed or example private key.
    order = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    key = network.keys.private(secret_exponent=secrets.randbelow(order - 1) + 1)
    address, wif = key.address(), key.wif()
    assert address.startswith(("m", "n")) and network.parse.wif(wif).address() == address
    created = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    verification_method = PROFILE_URL + "#testnet-key-1"
    metadata = {
        "network": "bitcoin_testnet", "address": address,
        "public_key_hex": key.sec().hex(), "created_at": created,
        "provider": "https://blockstream.info/testnet/api",
    }
    profile = {
        "@context": ["https://w3id.org/openbadges/v2", "https://w3id.org/blockcerts/v3"],
        "type": "Profile", "id": PROFILE_URL, "name": NAME, "url": WEBSITE,
        "publicKey": [{"id": "ecdsa-koblitz-pubkey:" + address, "created": created}],
        "verificationMethod": [{
            "id": verification_method, "type": "EcdsaSecp256k1VerificationKey2019",
            "controller": PROFILE_URL, "publicKeyHex": key.sec().hex(),
        }],
        "assertionMethod": [verification_method],
    }
    config = (
        "chain=bitcoin_testnet\n"
        f"issuing_address={address}\n"
        f"verification_method={verification_method}\n"
        "usb_name=/run/secrets\nkey_file=issuer_wif\n"
        "no_safe_mode=true\nmax_retry=1\nbitcoind=false\n"
        "tx_fee=0.00002\ndust_threshold=0.00000546\nsatoshi_per_byte=2\n"
    )
    environment = (
        'APP_NAME="SIFC Blockcerts API"\nAPP_ENV=development\nAPP_DEBUG=false\n'
        "API_KEY=" + secrets.token_urlsafe(32) + "\n"
        "API_BIND_HOST=127.0.0.1\nAPI_PORT=8000\n"
        "SQLITE_PATH=./data/sqlite/blockcerts.sqlite3\nBLOCKCERTS_WORKSPACE=./data/work\n"
        "ISSUANCE_MODE=mockchain\n"
        f'ISSUER_NAME="{NAME}"\nISSUER_PROFILE_URL={PROFILE_URL}\n'
        f"ISSUER_VERIFICATION_METHOD={verification_method}\n"
        "WORKER_ENABLED=true\nWORKER_POLL_SECONDS=1\n"
        "ISSUER_TIMEOUT_SECONDS=300\nCONFIRMATION_POLL_SECONDS=30\nMINIMUM_CONFIRMATIONS=1\n"
    )
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
    contents = [
        wif + "\n", environment, config,
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
    ]
    for path, content in zip(paths, contents):
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
            file.write(content)
    print(json.dumps(metadata, ensure_ascii=False))
    print("Configuracion creada; no se mostro ninguna clave privada ni API_KEY.")


if __name__ == "__main__":
    main()
