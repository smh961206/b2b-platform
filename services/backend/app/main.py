from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import APIError
from app.modules.iam.router import members_router
from app.modules.iam.router import router as auth_router
from app.modules.organizations.router import router as organizations_router
from app.modules.wechat.agent_router import router as agent_router
from app.modules.wechat.router import router as wechat_router
from app.modules.workflow.router import router as operations_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs" if settings.env != "production" else None,
    redoc_url=None,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next: Any):
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "request_id": getattr(request.state, "request_id", None),
            "error": {"code": "VALIDATION_ERROR", "message": str(exc), "details": None},
        },
    )


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "request_id": getattr(request.state, "request_id", None),
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        {
            "field": ".".join(str(part) for part in error["loc"] if part != "body"),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "request_id": getattr(request.state, "request_id", None),
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "请求字段不符合要求",
                "details": fields,
            },
        },
    )


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "api",
        "environment": settings.env,
        "side_effects": "enabled" if settings.allow_real_side_effects else "mock_only",
    }


@app.get(f"{settings.api_v1_prefix}/system/info", tags=["system"])
def system_info() -> dict[str, object]:
    return {
        "name": settings.app_name,
        "environment": settings.env,
        "mode": "modular_monolith",
        "wechat_mode": settings.wxauto_mode,
        "real_side_effects_allowed": settings.allow_real_side_effects,
    }


for api_router in (
    auth_router,
    members_router,
    organizations_router,
    wechat_router,
    agent_router,
    operations_router,
):
    app.include_router(api_router, prefix=settings.api_v1_prefix)
