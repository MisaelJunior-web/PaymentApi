import hashlib
import hmac
from fastapi import Depends, Header, Request
from fastapi.security import APIKeyHeader
from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError

api_key_header = APIKeyHeader(
    name="X-API-Key", 
    auto_error=False,
    description="Chave de API configurada na variável de ambiente API_KEY`.",
)

def require_api_key(
    api_key: str | None = Depends(api_key_header),
    settings: Settings = Depends(get_settings),
) -> None:
    if (
        api_key is None 
        or api_key != settings.api_key.get_secret_value()
    ):
        raise UnauthorizedError("API Key ausente ou inválida.", headers= {"WWW-Authenticate": "API Key"})

def compute_signature(secret: str, payload: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()

async def verify_webhook_signature(
        request: Request,
        x_signature: str | None = Header(
            default=None,
            description="Assinatura HMAC-SHA256 do corpo bruto: `sha256=<hash>`",
        ),
        settings: Settings = Depends(get_settings),
) -> None:
    body = await request.body()
    expected_signature = compute_signature(settings.webhook_secret.get_secret_value(), body)
    if(not x_signature or not hmac.compare_digest(x_signature, expected_signature)):
        raise UnauthorizedError("Assinatura de webhook ausente ou inválida.")