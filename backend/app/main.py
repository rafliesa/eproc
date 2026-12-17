from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.sources import INVALID_URL, STORAGE_UNAVAILABLE, router
from app.modules.sources import WorkbookReadError

app = FastAPI(title="eProc", version="0.1.0")
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(status_code=422, content=INVALID_URL)


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(WorkbookReadError)
async def storage_failure(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content=STORAGE_UNAVAILABLE)
