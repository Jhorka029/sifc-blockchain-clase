from hmac import compare_digest

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from app.core.config import Settings
from app.repositories.issuance import IssuanceRepository

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def settings_dependency(request: Request) -> Settings:
    return request.app.state.settings


def require_api_key(
    provided: str | None = Security(api_key_header),
    settings: Settings = Depends(settings_dependency),
):
    expected = settings.api_key.get_secret_value() if settings.api_key else ""
    if not expected:
        raise HTTPException(status_code=503, detail="Configura API_KEY en el servidor.")
    if provided is None or not compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Credencial de API invalida.")


def repository_dependency(request: Request) -> IssuanceRepository:
    return request.app.state.repository
