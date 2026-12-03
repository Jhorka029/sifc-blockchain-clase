import json
from pathlib import Path

import requests
from fastapi import APIRouter, Depends

from app.api.dependencies import require_api_key, settings_dependency
from app.core.config import Settings
from app.core.errors import ServiceError
from app.services.blockchain_service import BitcoinTestnetProvider

router = APIRouter(prefix="/api/v1/issuer", tags=["issuer"], dependencies=[Depends(require_api_key)])


def public_profile():
    path = Path(__file__).resolve().parents[3] / "config" / "issuer-profile.testnet.json"
    if not path.is_file():
        raise ServiceError("issuer_not_configured", "Falta el perfil publico del emisor.", 503)
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("")
def get_issuer(settings: Settings = Depends(settings_dependency)):
    profile = public_profile()
    return {
        "name": settings.issuer_name,
        "profile_url": str(settings.issuer_profile_url),
        "website": profile["url"],
        "mode": settings.issuance_mode,
        "testnet_address": profile["publicKey"][0]["id"].split(":", 1)[1],
        "network": "bitcoin_testnet",
        "provider": BitcoinTestnetProvider.base_url,
        "requires_real_money": False,
        "profile_document": profile,
    }


@router.get("/balance")
def get_balance():
    profile = public_profile()
    address = profile["publicKey"][0]["id"].split(":", 1)[1]
    try:
        balance = BitcoinTestnetProvider().get_balance(address)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        raise ServiceError(
            "blockchain_provider_unavailable",
            "No se pudo consultar el saldo de prueba. Intenta nuevamente.",
            503,
        ) from None
    return {
        "network": "bitcoin_testnet", "address": address,
        "balance_satoshis": balance, "is_test": True, "requires_real_money": False,
    }
