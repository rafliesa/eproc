from pydantic import BaseModel


class ApiError(Exception):
    """An expected failure with a message that is safe to show."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(code)
        self.status = status
        self.content = error_content(code, message)


class AccessErrorDetail(BaseModel):
    code: str
    message: str


class AccessErrorResponse(BaseModel):
    error: AccessErrorDetail


def error_content(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def error_response(description: str, code: str, message: str) -> dict:
    return {
        "model": AccessErrorResponse,
        "description": description,
        "content": {"application/json": {"example": error_content(code, message)}},
    }
