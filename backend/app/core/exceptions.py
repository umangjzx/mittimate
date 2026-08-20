"""
Custom application exceptions and HTTP error handlers.
"""
from __future__ import annotations

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application error."""
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None, details: dict | None = None):
        self.message = message or self.__class__.message
        self.details = details or {}
        super().__init__(self.message)


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "Resource not found."


class ValidationError(AppError):
    status_code = 422
    error_code = "VALIDATION_ERROR"
    message = "Input validation failed."


class AuthenticationError(AppError):
    status_code = 401
    error_code = "AUTHENTICATION_FAILED"
    message = "Authentication failed."


class AuthorizationError(AppError):
    status_code = 403
    error_code = "AUTHORIZATION_FAILED"
    message = "You do not have permission to perform this action."


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"
    message = "Resource already exists or conflicts with an existing record."


class SatelliteDataError(AppError):
    status_code = 503
    error_code = "SATELLITE_DATA_UNAVAILABLE"
    message = "Satellite data could not be acquired. This may be due to cloud coverage, API limits, or invalid geometry."


class InsufficientDataError(AppError):
    status_code = 422
    error_code = "INSUFFICIENT_DATA"
    message = "Insufficient observations for reliable analysis."


class ModelNotReadyError(AppError):
    status_code = 503
    error_code = "MODEL_NOT_READY"
    message = "The requested ML model is not available. Demo mode may be active."


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error_code,
            "message": exc.message,
            "details": exc.details,
            "path": str(request.url),
        },
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": f"HTTP_{exc.status_code}",
            "message": exc.detail,
            "path": str(request.url),
        },
    )
