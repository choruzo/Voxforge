"""OpenAI-shaped stable error responses (ADR 0003)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from voxforge.engines.base import (
    EngineTimeoutError,
    EngineUnavailableError,
    SynthesisCancelledError,
    ValidationError,
    VoxforgeError,
)
from voxforge.observability.metrics import observe_engine_error


class APIError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        param: str | None = None,
        error_type: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.param = param
        self.error_type = error_type or (
            "invalid_request_error" if status_code < 500 else "server_error"
        )


def error_body(
    *,
    message: str,
    error_type: str,
    param: str | None,
    code: str,
) -> dict[str, Any]:
    return {
        "error": {
            "message": message,
            "type": error_type,
            "param": param,
            "code": code,
        }
    }


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    param: str | None = None,
    error_type: str | None = None,
) -> JSONResponse:
    resolved_type = error_type or ("invalid_request_error" if status_code < 500 else "server_error")
    return JSONResponse(
        status_code=status_code,
        content=error_body(
            message=message,
            error_type=resolved_type,
            param=param,
            code=code,
        ),
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        code = "invalid_input"
        param: str | None = None
        message = "Invalid request payload"
        if errors:
            first: Mapping[str, Any] = errors[0]
            location = first.get("loc", ())
            if isinstance(location, (list, tuple)) and location:
                candidate = location[-1]
                if candidate != "body":
                    param = str(candidate)
            error_kind = str(first.get("type", ""))
            if error_kind == "extra_forbidden":
                code = "unsupported_parameter"
                message = f"Unknown parameter '{param}' is not supported"
            elif error_kind == "missing":
                code = "invalid_input"
                message = f"Missing required parameter '{param}'"
            elif error_kind in {"float_parsing", "int_parsing", "string_type", "bool_parsing"}:
                code = "invalid_input"
                message = f"Invalid value for parameter '{param}'"
        return error_response(422, code, message, param=param)

    @app.exception_handler(APIError)
    async def _api_error(_request: Request, exc: APIError) -> JSONResponse:
        return error_response(
            exc.status_code,
            exc.code,
            exc.message,
            param=exc.param,
            error_type=exc.error_type,
        )

    @app.exception_handler(VoxforgeError)
    async def _voxforge_error(_request: Request, exc: VoxforgeError) -> JSONResponse:
        if isinstance(exc, SynthesisCancelledError):
            status_code = 499
        else:
            status_code = exc.status_code
        if isinstance(exc, EngineUnavailableError):
            message = exc.message or "Engine is unavailable"
        elif isinstance(exc, EngineTimeoutError):
            message = exc.message or "Engine timed out"
        elif isinstance(exc, ValidationError):
            message = exc.message or "Invalid request"
        elif isinstance(exc, SynthesisCancelledError):
            message = exc.message or "Synthesis cancelled"
        else:
            message = "Internal server error"
            status_code = 500
        if isinstance(exc, (EngineUnavailableError, EngineTimeoutError)):
            observe_engine_error(exc.code)
        error_type = "invalid_request_error" if status_code < 500 else "engine_error"
        param = exc.param
        if param is None and exc.code in {"unsupported_voice", "voice_incompatible"}:
            param = "voice"
        elif param is None and exc.code == "unsupported_language":
            param = "language"
        return error_response(
            status_code,
            exc.code,
            message,
            param=param,
            error_type=error_type,
        )

    @app.exception_handler(Exception)
    async def _unhandled_error(_request: Request, _exc: Exception) -> JSONResponse:
        return error_response(500, "internal_error", "Internal server error")
