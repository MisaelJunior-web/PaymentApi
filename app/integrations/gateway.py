import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol
import httpx
from app.core.exceptions import (
    GatewayError,
    GatewayTimeoutError,
    GatewayUnavailableError,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GatewayPayment:
    gateway_id: str
    status: str
    pix_code: str | None = None


class PaymentGateway(Protocol):
    def create_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        method: str,
        reference: str,
        description: str | None = None,
        customer_name: str | None = None,
        customer_email: str | None = None,
        simulate_status: str | None = None,
    ) -> GatewayPayment: ...

    def get_payment(self, gateway_id: str) -> GatewayPayment: ...

    def cancel_payment(self, gateway_id: str, reason: str | None = None) -> GatewayPayment: ...


class JuntosSeFazClient:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout: float = 10.0,
        client: httpx.Client | None = None,
    ):
        self._client = client or httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        )

    def create_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        method: str,
        reference: str,
        description: str | None = None,
        customer_name: str | None = None,
        customer_email: str | None = None,
        simulate_status: str | None = None,
    ) -> GatewayPayment:
        body: dict[str, Any] = {
            "amount": float(amount),
            "currency": currency,
            "method": method,
            "reference": reference,
        }
        if description:
            body["description"] = description
        if customer_name:
            body["name"] = customer_name
        if customer_email:
            body["email"] = customer_email
        if simulate_status:
            body["status"] = simulate_status
        return self._parse(self._request("POST", "/payments", json=body))

    def get_payment(self, gateway_id: str) -> GatewayPayment:
        return self._parse(self._request("GET", f"/payments/{gateway_id}"))

    def cancel_payment(self, gateway_id: str, reason: str | None = None) -> GatewayPayment:
        body = {"reason": reason} if reason else {}
        return self._parse(self._request("POST", f"/payments/{gateway_id}/cancel", json=body))

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            logger.warning("gateway timeout", extra={"path": path, "method": method})
            raise GatewayTimeoutError("O gateway de pagamentos não respondeu a tempo.") from exc
        except httpx.TransportError as exc:
            logger.warning("gateway unreachable", extra={"path": path, "error": type(exc).__name__})
            raise GatewayError("Não foi possível conectar ao gateway de pagamentos.") from exc

        if response.status_code >= 400:
            raise self._map_error(response)

        try:
            data = response.json()
        except ValueError as exc:
            raise GatewayError("O gateway retornou uma resposta que não é JSON válido.") from exc
        if not isinstance(data, dict):
            raise GatewayError("O gateway retornou uma resposta em formato inesperado.")
        return data

    @staticmethod
    def _map_error(response: httpx.Response) -> GatewayError:
        status = response.status_code
        try:
            gateway_code = response.json().get("error")
        except (ValueError, AttributeError):
            gateway_code = None
        details = {"gateway_status": status, "gateway_error": gateway_code}
        logger.warning("gateway error response", extra=details)

        if status == 401:
            return GatewayError("Credenciais do gateway rejeitadas.", details=details)
        if status == 429:
            retry_after = response.headers.get("Retry-After")
            headers = {"Retry-After": retry_after} if retry_after else None
            return GatewayUnavailableError(
                "O gateway limitou as requisições. Tente novamente em instantes.",
                details=details,
                headers=headers,
            )
        if status == 422:
            return GatewayError("O gateway rejeitou os dados do pagamento.", details=details)
        if status == 404:
            return GatewayError("Recurso não encontrado no gateway.", details=details)
        return GatewayError("O gateway retornou um erro inesperado.", details=details)

    @staticmethod
    def _parse(data: dict[str, Any]) -> GatewayPayment:
        gateway_id, status = data.get("id"), data.get("status")
        if not isinstance(gateway_id, str) or not isinstance(status, str):
            raise GatewayError("Resposta do gateway sem os campos obrigatórios 'id' e 'status'.")
        return GatewayPayment(gateway_id=gateway_id, status=status, pix_code=data.get("pix_code"))

    def close(self) -> None:
        self._client.close()