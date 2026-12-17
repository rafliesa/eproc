from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.access import INVALID_ACCESS
from app.api.access import router as access_router
from app.api.ai import router as ai_router
from app.api.errors import ApiError, error_content
from app.api.session import INVALID_LOGIN
from app.api.session import router as session_router
from app.api.sources import INVALID_URL, STORAGE_UNAVAILABLE
from app.api.sources import router as sources_router
from app.api.tenders import INVALID_QUERY
from app.api.tenders import router as tenders_router
from app.modules.sources import WorkbookReadError

app = FastAPI(title="eProc", version="0.1.0")
app.include_router(session_router)
app.include_router(access_router)
app.include_router(sources_router)
app.include_router(tenders_router)
app.include_router(ai_router)


@app.exception_handler(ApiError)
async def expected_failure(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.content)


@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    if request.url.path.startswith("/api/tenders"):
        return JSONResponse(status_code=422, content=INVALID_QUERY)
    # Fixed responses keep submitted secrets out of validation details.
    if request.url.path == "/api/session":
        return JSONResponse(status_code=422, content=error_content(*INVALID_LOGIN))
    if request.url.path.endswith("/access"):
        return JSONResponse(status_code=422, content=error_content(*INVALID_ACCESS))
    return JSONResponse(status_code=422, content=INVALID_URL)


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(WorkbookReadError)
async def storage_failure(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content=STORAGE_UNAVAILABLE)
