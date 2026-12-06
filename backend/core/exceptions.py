from fastapi import HTTPException, status


class GeoSentinelError(Exception):
    """Base domain exception for GeoSentinel AI."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ValidationError(GeoSentinelError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status.HTTP_422_UNPROCESSABLE_ENTITY)


class NotFoundError(GeoSentinelError):
    def __init__(self, resource: str, identifier: object) -> None:
        super().__init__(f"{resource} '{identifier}' not found", status.HTTP_404_NOT_FOUND)


class AuthorizationError(HTTPException):
    def __init__(self, detail: str = "Insufficient permissions for this action") -> None:
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
