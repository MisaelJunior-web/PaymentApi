
from typing import Any


class AppException(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.details = details
        self.headers = headers


class UnauthorizedError(AppException):
    status_code = 401
    code = "unauthorized"


class NotFoundError(AppException):
    status_code = 404
    code = "not_found"


class ConflictError(AppException):
    status_code = 409
    code = "conflict"


class GatewayError(AppException):
    status_code = 502
    code = "gateway_error"


class GatewayTimeoutError(GatewayError):
    status_code = 504
    code = "gateway_timeout"


class GatewayUnavailableError(GatewayError):
    status_code = 503
    code = "gateway_unavailable"


class ValidationAppError(AppException):
    status_code = 422
    code = "validation_error"
