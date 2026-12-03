
import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import configure_logging, request_id_ctx
from app.routers import health, payments, webhooks

logger = logging.getLogger("app.request")

DESCRIPTION = """
API de **transações de pagamento** integrada ao sandbox do **Juntos Se Faz**.

### Fluxo
1. `POST /payments` valida o corpo, grava o pagamento (`PENDING`) e o cria no gateway.
2. O status devolvido pelo gateway define o estado: `PROCESSING`, `APPROVED`, `DECLINED` ou `FAILED`.
3. O desfecho final chega via `POST /webhooks/juntosefaz` (ou `POST /payments/{id}/sync`).
4. Pagamentos em `PROCESSING` podem ser cancelados com `POST /payments/{id}/cancel`.

### Autenticação
Endpoints de `/payments` exigem o header **`X-API-Key`** (botão **Authorize** abaixo).
O webhook é autenticado por assinatura HMAC-SHA256 no header `X-Signature`.

### Erros
Todos os erros seguem o formato `{"error": {"code", "message", "details"}}`.
"""

TAGS = [
    {
        "name": "Pagamentos",
        "description": "Criação, consulta, histórico, sincronização e cancelamento.",
    },
    {
        "name": "Webhooks",
        "description": "Recebimento de eventos do gateway (assinatura HMAC + idempotência).",
    },
    {
        "name": "Infra",
        "description": "Verificação de saúde do serviço.",
    },
]


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details=None,
    headers=None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
            }
        },
        headers=headers,
    )


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=DESCRIPTION,
        openapi_tags=TAGS,
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()

        try:
            response = await call_next(request)
        finally:
            duration_ms = round(
                (time.perf_counter() - started) * 1000,
                2,
            )

            logger.info(
                "request completed",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": duration_ms,
                },
            )

            request_id_ctx.reset(token)

        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(AppException)
    async def app_error_handler(
        _: Request,
        exc: AppException,
    ):
        return _error_response(
            exc.status_code,
            exc.code,
            exc.message,
            exc.details,
            exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        _: Request,
        exc: RequestValidationError,
    ):
        details = [
            {
                "field": ".".join(str(p) for p in err["loc"]),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]

        return _error_response(
            422,
            "validation_error",
            "Dados de entrada inválidos.",
            details,
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(
        _: Request,
        exc: Exception,
    ):
        logger.exception("unhandled error")

        return _error_response(
            500,
            "internal_error",
            "Erro interno inesperado.",
        )

    app.include_router(health.router)
    app.include_router(payments.router)
    app.include_router(webhooks.router)

    return app


app = create_app()
