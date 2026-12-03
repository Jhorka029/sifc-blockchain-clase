from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.certificates import router as certificates_router
from app.api.routes.issuer import router as issuer_router
from app.api.routes.certificate_batches import router as certificate_batches_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.verification import router as verification_router

router = APIRouter()
router.include_router(health_router)
router.include_router(certificates_router)
router.include_router(certificate_batches_router)
router.include_router(issuer_router)
router.include_router(dashboard_router)
router.include_router(verification_router)
