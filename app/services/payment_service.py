import logging
from datetime import datetime
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.exceptions import ConflictError, GatewayError, NotFoundError
from app.domain.status import PaymentStatus, can_transition, is_terminal, map_gateway_status
from app.integrations.gateway import GatewayPayment, PaymentGateway
from app.models.payment import Payment
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import PaymentCancel, PaymentCreate

logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(self, db: Session, gateway: PaymentGateway):
        self.db = db
        self.gateway = gateway
        self.repo = PaymentRepository(db)

    def create(self, data: PaymentCreate, idempotency_key: str | None = None) -> tuple[Payment, bool]:
        """Cria o pagamento. Retorna (pagamento, criado_agora)."""
        if idempotency_key:
            existing = self.repo.get_by_idempotency_key(idempotency_key)
            if existing:
                return self._replay(existing, data), False

        payment = Payment(
            idempotency_key=idempotency_key,
            amount=data.amount,
            currency=data.currency,
            method=data.method.value,
            description=data.description,
            customer_name=data.customer_name,
            customer_email=data.customer_email,
            status=PaymentStatus.PENDING,
        )
        try:
            self.repo.add(payment)
            # Persistimos ANTES de chamar o gateway, para haver registro local em caso de falha.
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            existing = self.repo.get_by_idempotency_key(idempotency_key) if idempotency_key else None
            if existing is None:
                raise
            return self._replay(existing, data), False

        try:
            result = self.gateway.create_payment(
                amount=payment.amount,
                currency=payment.currency,
                method=payment.method,
                reference=payment.id,
                description=payment.description,
                customer_name=payment.customer_name,
                customer_email=payment.customer_email,
                simulate_status=data.sandbox_simulate_status,
            )
        except GatewayError as exc:
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = exc.message[:255]
            self.db.commit()
            logger.error(
                "payment failed at gateway",
                extra={"payment_id": payment.id, "error_code": exc.code},
            )
            exc.details = {**(exc.details or {}), "payment_id": payment.id}
            raise

        payment.gateway_payment_id = result.gateway_id
        payment.pix_code = result.pix_code
        self._apply_gateway_result(payment, result)
        self.db.commit()
        logger.info(
            "payment created",
            extra={"payment_id": payment.id, "status": payment.status.value},
        )
        return payment, True

    @staticmethod
    def _replay(existing: Payment, data: PaymentCreate) -> Payment:
        same = (
            existing.amount == data.amount
            and existing.currency == data.currency
            and existing.method == data.method.value
        )
        if not same:
            raise ConflictError(
                "Idempotency-Key já utilizada com um corpo de requisição diferente.",
                details={"payment_id": existing.id},
            )
        return existing

    def get(self, payment_id: str) -> Payment:
        payment = self.repo.get(payment_id)
        if payment is None:
            raise NotFoundError("Pagamento não encontrado.")
        return payment

    def list(
        self,
        *,
        status: PaymentStatus | None,
        method: str | None,
        created_from: datetime | None,
        created_to: datetime | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Payment], int]:
        return self.repo.list(
            status=status,
            method=method,
            created_from=created_from,
            created_to=created_to,
            page=page,
            page_size=page_size,
        )

    def sync(self, payment_id: str) -> Payment:
        """Consulta o status atual no gateway e aplica a transição, se válida."""
        payment = self.get(payment_id)
        if not payment.gateway_payment_id:
            raise ConflictError("Este pagamento não possui registro no gateway para sincronizar.")
        if is_terminal(payment.status):
            return payment

        result = self.gateway.get_payment(payment.gateway_payment_id)
        self._apply_gateway_result(payment, result)
        self.db.commit()
        return payment

    def cancel(self, payment_id: str, data: PaymentCancel) -> Payment:
        payment = self.get(payment_id)
        if not payment.gateway_payment_id or not can_transition(payment.status, PaymentStatus.CANCELLED):
            raise ConflictError(
                f"Um pagamento com status {payment.status.value} não pode ser cancelado.",
                details={"status": payment.status.value},
            )

        result = self.gateway.cancel_payment(payment.gateway_payment_id, data.reason)
        if map_gateway_status(result.status) != PaymentStatus.CANCELLED:
            raise GatewayError(
                "O gateway não confirmou o cancelamento.",
                details={"gateway_status": result.status},
            )
        self._apply_gateway_result(payment, result)
        self.db.commit()
        logger.info("payment cancelled", extra={"payment_id": payment.id})
        return payment

    def _apply_gateway_result(self, payment: Payment, result: GatewayPayment) -> bool:
        return apply_gateway_status(payment, result.status)


def apply_gateway_status(payment: Payment, gateway_status: str) -> bool:
    """Atualiza o pagamento a partir de um status do gateway. Transições inválidas são ignoradas."""
    payment.gateway_status = gateway_status
    target = map_gateway_status(gateway_status)
    if target is None:
        logger.warning(
            "unknown gateway status ignored",
            extra={"payment_id": payment.id, "gateway_status": gateway_status},
        )
        return False
    if target == payment.status:
        return False
    if not can_transition(payment.status, target):
        logger.warning(
            "invalid status transition ignored",
            extra={"payment_id": payment.id, "from": payment.status.value, "to": target.value},
        )
        return False
    logger.info(
        "payment status changed",
        extra={"payment_id": payment.id, "from": payment.status.value, "to": target.value},
    )
    payment.status = target
    return True