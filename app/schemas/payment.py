from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer
from app.domain.status import PaymentStatus

Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class PaymentMethod(str, Enum):
    PIX = "pix"
    CREDIT_CARD = "credit_card"
    BOLETO = "boleto"


class PaymentCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "amount": 149.90,
                    "currency": "BRL",
                    "method": "pix",
                    "description": "Pedido #1042 - Camiseta preta M",
                    "customer_name": "Maria Silva",
                    "customer_email": "maria@example.com",
                }
            ]
        },
    )

    amount: Decimal = Field(
        gt=0, max_digits=12, decimal_places=2, description="Valor do pagamento (máx. 2 casas decimais)."
    )
    currency: Literal["BRL"] = Field(default="BRL", description="Moeda. Apenas BRL é suportada.")
    method: PaymentMethod = Field(description="Forma de pagamento.")
    description: str | None = Field(default=None, max_length=255)
    customer_name: str | None = Field(default=None, min_length=1, max_length=120)
    customer_email: EmailStr | None = None
    sandbox_simulate_status: Literal["pending", "approved", "declined", "failed"] | None = Field(
        default=None,
        description=(
            "**Somente sandbox.** Faz o gateway simular o desfecho do pagamento, "
            "útil para testar cenários de aprovação, recusa e falha."
        ),
    )


class PaymentResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": "0b6f1c1e-6a53-4c2f-9d8e-3f0c5f7f1a11",
                    "amount": 149.9,
                    "currency": "BRL",
                    "method": "pix",
                    "description": "Pedido #1042 - Camiseta preta M",
                    "customer_name": "Maria Silva",
                    "customer_email": "maria@example.com",
                    "status": "PROCESSING",
                    "failure_reason": None,
                    "gateway_payment_id": "payments_0123456789abcdef",
                    "gateway_status": "pending",
                    "pix_code": "SIMULATED_PIX_NOT_PAYABLE_payments_0123456789abcdef",
                    "created_at": "2026-12-03T14:00:00Z",
                    "updated_at": "2026-12-03T14:00:01Z",
                }
            ]
        },
    )

    id: str
    amount: Money
    currency: str
    method: str
    description: str | None
    customer_name: str | None
    customer_email: str | None
    status: PaymentStatus
    failure_reason: str | None
    gateway_payment_id: str | None
    gateway_status: str | None
    pix_code: str | None = Field(description="Código Pix (copia e cola), quando aplicável.")
    created_at: datetime
    updated_at: datetime


class PaymentList(BaseModel):
    items: list[PaymentResponse]
    total: int = Field(description="Total de registros que atendem aos filtros.")
    page: int
    page_size: int


class PaymentCancel(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{"reason": "Cliente desistiu"}]})

    reason: str | None = Field(default=None, max_length=255)