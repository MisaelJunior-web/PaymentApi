from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, Query, Response, status
from app.core.exceptions import ValidationAppError
from app.core.security import require_api_key
from app.domain.status import PaymentStatus
from app.routers.deps import get_payment_service
from app.schemas.common import ErrorResponse
from app.schemas.payment import (
    PaymentCancel,
    PaymentCreate,
    PaymentList,
    PaymentMethod,
    PaymentResponse,
)
from app.services.payment_service import PaymentService

router = APIRouter(
    prefix="/payments",
    tags=["Pagamentos"],
    dependencies=[Depends(require_api_key)],
)

_AUTH = {401: {"model": ErrorResponse, "description": "API key ausente ou inválida."}}
_VALIDATION = {422: {"model": ErrorResponse, "description": "Dados de entrada inválidos."}}
_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Pagamento não encontrado."}}
_GATEWAY = {
    502: {
        "model": ErrorResponse,
        "description": "O gateway retornou erro ou resposta inválida.",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "gateway_error",
                        "message": "O gateway retornou um erro inesperado.",
                        "details": {"gateway_status": 500, "payment_id": "0b6f1c1e-6a53-4c2f-9d8e-3f0c5f7f1a11"},
                    }
                }
            }
        },
    },
    503: {"model": ErrorResponse, "description": "Gateway indisponível ou com limite de requisições excedido."},
    504: {"model": ErrorResponse, "description": "Timeout ao chamar o gateway."},
}


def _as_utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@router.post(
    "",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar pagamento",
    description=(
        "Registra o pagamento localmente e o cria no gateway (Juntos Se Faz, sandbox).\n\n"
        "- O status inicial vem do gateway: normalmente `PROCESSING`; com "
        "`sandbox_simulate_status` pode vir `APPROVED`, `DECLINED` ou `FAILED`.\n"
        "- Envie `Idempotency-Key` para tornar a criação segura contra reenvios: a mesma chave "
        "com o mesmo corpo devolve o pagamento original (HTTP 200) sem criar outro.\n"
        "- Se o gateway falhar, o pagamento fica registrado como `FAILED` e o `payment_id` "
        "vem em `error.details`."
    ),
    responses={
        200: {"model": PaymentResponse, "description": "Reenvio idempotente: pagamento já existente."},
        409: {"model": ErrorResponse, "description": "Idempotency-Key reutilizada com corpo diferente."},
        **_AUTH,
        **_VALIDATION,
        **_GATEWAY,
    },
)
def create_payment(
    body: PaymentCreate,
    response: Response,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
        description="Chave única por tentativa de pagamento (ex.: UUID).",
    ),
    service: PaymentService = Depends(get_payment_service),
):
    payment, created = service.create(body, idempotency_key)
    if not created:
        response.status_code = status.HTTP_200_OK
    return payment


@router.get(
    "",
    response_model=PaymentList,
    summary="Listar pagamentos (histórico)",
    description="Histórico paginado, do mais recente para o mais antigo, com filtros opcionais.",
    responses={**_AUTH, **_VALIDATION},
)
def list_payments(
    status_: PaymentStatus | None = Query(default=None, alias="status", description="Filtra por status."),
    method: PaymentMethod | None = Query(default=None, description="Filtra por forma de pagamento."),
    created_from: datetime | None = Query(
        default=None, description="Criados a partir de (ISO 8601). Sem fuso, assume UTC."
    ),
    created_to: datetime | None = Query(
        default=None, description="Criados até (ISO 8601). Sem fuso, assume UTC."
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    service: PaymentService = Depends(get_payment_service),
):
    created_from, created_to = _as_utc(created_from), _as_utc(created_to)
    if created_from and created_to and created_from > created_to:
        raise ValidationAppError("`created_from` não pode ser posterior a `created_to`.")
    items, total = service.list(
        status=status_,
        method=method.value if method else None,
        created_from=created_from,
        created_to=created_to,
        page=page,
        page_size=page_size,
    )
    return PaymentList(items=items, total=total, page=page, page_size=page_size)


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    summary="Consultar pagamento",
    description="Retorna o pagamento conforme o estado salvo localmente (sem chamar o gateway).",
    responses={**_AUTH, **_NOT_FOUND},
)
def get_payment(payment_id: str, service: PaymentService = Depends(get_payment_service)):
    return service.get(payment_id)


@router.post(
    "/{payment_id}/sync",
    response_model=PaymentResponse,
    summary="Sincronizar status com o gateway",
    description=(
        "Consulta o gateway e atualiza o status local, respeitando as transições permitidas. "
        "Útil quando um webhook não chegou.\n\n"
        "> No sandbox do Juntos Se Faz a consulta `GET /payments/:id` é simulada e sempre devolve "
        "`pending`; por isso uma sincronização nunca regride um pagamento já finalizado."
    ),
    responses={
        409: {"model": ErrorResponse, "description": "Pagamento sem registro no gateway."},
        **_AUTH,
        **_NOT_FOUND,
        **_GATEWAY,
    },
)
def sync_payment(payment_id: str, service: PaymentService = Depends(get_payment_service)):
    return service.sync(payment_id)


@router.post(
    "/{payment_id}/cancel",
    response_model=PaymentResponse,
    summary="Cancelar pagamento",
    description="Cancela no gateway um pagamento em `PROCESSING`. Outros estados retornam 409.",
    responses={
        409: {"model": ErrorResponse, "description": "O status atual não permite cancelamento."},
        **_AUTH,
        **_NOT_FOUND,
        **_VALIDATION,
        **_GATEWAY,
    },
)
def cancel_payment(
    payment_id: str,
    body: PaymentCancel | None = None,
    service: PaymentService = Depends(get_payment_service),
):
    return service.cancel(payment_id, body or PaymentCancel())