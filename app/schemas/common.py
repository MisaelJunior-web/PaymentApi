from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ErrorBody(BaseModel):
    code: str = Field(description="Código estável do erro, para tratamento programático.")
    message: str = Field(description="Mensagem legível para humanos.")
    details: Any | None = Field(default=None, description="Informações adicionais (ex.: campos inválidos).")


class ErrorResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"error": {"code": "not_found", "message": "Pagamento não encontrado.", "details": None}}
            ]
        }
    )
    error: ErrorBody