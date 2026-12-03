from datetime import datetime
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.domain.status import PaymentStatus
from app.models.payment import Payment


class PaymentRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, payment: Payment) -> Payment:
        self.db.add(payment)
        self.db.flush()
        return payment

    def get(self, payment_id: str) -> Payment | None:
        return self.db.get(Payment, payment_id)

    def get_by_idempotency_key(self, key: str) -> Payment | None:
        return self.db.scalar(select(Payment).where(Payment.idempotency_key == key))

    def get_by_gateway_id(self, gateway_id: str) -> Payment | None:
        return self.db.scalar(select(Payment).where(Payment.gateway_payment_id == gateway_id))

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
        conditions = []
        if status:
            conditions.append(Payment.status == status)
        if method:
            conditions.append(Payment.method == method)
        if created_from:
            conditions.append(Payment.created_at >= created_from)
        if created_to:
            conditions.append(Payment.created_at <= created_to)

        total = self.db.scalar(select(func.count()).select_from(Payment).where(*conditions)) or 0
        items = self.db.scalars(
            select(Payment)
            .where(*conditions)
            .order_by(Payment.created_at.desc(), Payment.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return list(items), total