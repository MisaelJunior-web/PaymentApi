from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.security import verify_webhook_signature
from app.db.session import get_db
from app.schemas.common import ErrorResponse
from app.schemas.webhook import WebhookAck, WebhookEventIn
from app.services.webhook_service import WebhookService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post(
    "/juntosefaz",
    response_model=WebhookAck,
    dependencies=[Depends(verify_webhook_signature)],
    summary="Receber webhook do gateway",
    description=(
        "Atualiza o status de um pagamento a partir de um evento do gateway.\n\n"
        "**Autenticação:** header `X-Signature: sha256=<hmac_hex>`, onde o HMAC-SHA256 é calculado "
        "sobre o corpo bruto da requisição usando `WEBHOOK_SECRET`.\n\n"
        "**Idempotência:** `event_id` é único. Reenvios do mesmo evento retornam `200` com "
        "`status: duplicate` e não alteram nada. Transições inválidas (ex.: `APPROVED` → `PROCESSING`) "
        "são ignoradas, então eventos fora de ordem não corrompem o estado.\n\n"
        "> A documentação do sandbox não define o formato dos webhooks; este é o contrato adotado "
        "por esta API."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Assinatura inválida ou ausente."},
        422: {"model": ErrorResponse, "description": "Corpo do evento inválido."},
    },
)
def receive_juntosefaz_webhook(event: WebhookEventIn, db: Session = Depends(get_db)):
    return WebhookAck(status=WebhookService(db).process(event))  # type: ignore[arg-type]