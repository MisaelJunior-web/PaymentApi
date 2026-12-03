import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.webhook_event import WebhookEvent
from app.repositories.payment_repository import PaymentRepository
from app.schemas.webhook import WebhookEventIn
from app.services.payment_service import apply_gateway_status

logger = logging.getLogger(__name__)


class WebhookService:
    def __init__(self, db: Session):
        self.db = db
        self.payments = PaymentRepository(db)

    def process(self, event: WebhookEventIn) -> str:
        record = WebhookEvent(
            event_id=event.event_id,
            event_type=event.type,
            payload=event.model_dump(),
            outcome="received",
        )
        try:
            self.db.add(record)
            self.db.flush()  # UNIQUE(event_id) decide quem processa o evento
        except IntegrityError:
            self.db.rollback()
            logger.info("duplicate webhook event ignored", extra={"event_id": event.event_id})
            return "duplicate"

        if not event.type.startswith("payment."):
            record.outcome = "ignored_event_type"
            self.db.commit()
            return "ignored"

        payment = self.payments.get_by_gateway_id(event.data.id)
        if payment is None:
            record.outcome = "ignored_unknown_payment"
            self.db.commit()
            logger.warning(
                "webhook for unknown payment",
                extra={"event_id": event.event_id, "gateway_payment_id": event.data.id},
            )
            return "ignored"

        changed = apply_gateway_status(payment, event.data.status)
        record.outcome = "processed" if changed else "ignored_no_change"
        self.db.commit()
        return "processed" if changed else "ignored"