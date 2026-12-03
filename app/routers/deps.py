from functools import lru_cache
from fastapi import Depends
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.db.session import get_db
from app.integrations.gateway import JuntosSeFazClient, PaymentGateway
from app.services.payment_service import PaymentService


@lru_cache
def _gateway_singleton() -> JuntosSeFazClient:
    settings = get_settings()
    return JuntosSeFazClient(
        base_url=settings.gateway_base_url,
        token=settings.gateway_token.get_secret_value(),
        timeout=settings.gateway_timeout_seconds,
    )


def get_gateway() -> PaymentGateway:
    return _gateway_singleton()


def get_payment_service(
    db: Session = Depends(get_db), gateway: PaymentGateway = Depends(get_gateway)
) -> PaymentService:
    return PaymentService(db, gateway)