from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class WebhookPaymentData(BaseModel):
    id: str = Field(min_length=1, max_length=64, description="ID do pagamento no gateway.")
    status: str = Field(min_length=1, max_length=32, description="Novo status no gateway (ex.: approved).")


class WebhookEventIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "event_id": "evt_20261203_0001",
                    "type": "payment.updated",
                    "data": {"id": "payments_0123456789abcdef", "status": "approved"},
                }
            ]
        }
    )

    event_id: str = Field(min_length=1, max_length=128, description="ID único do evento (chave de idempotência).")
    type: str = Field(min_length=1, max_length=64, description="Tipo do evento. Apenas `payment.*` é processado.")
    data: WebhookPaymentData


class WebhookAck(BaseModel):
    status: Literal["processed", "duplicate", "ignored"] = Field(
        description=(
            "`processed`: status do pagamento atualizado. `duplicate`: evento já recebido antes. "
            "`ignored`: evento válido, mas sem efeito (pagamento desconhecido, tipo irrelevante ou transição inválida)."
        )
    )