"""Production agent: authentication, shared admission controls and JSON logs."""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import logging
import math
import time
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from redis.exceptions import RedisError

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, record_cost, release_budget
from app.rate_limiter import check_rate_limit
from app.redis_client import r, redis_healthy
from utils.mock_llm import MOCK_RESPONSES, ask as llm_ask


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            **getattr(record, "fields", {}),
        }, ensure_ascii=False)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("production_agent")
logger.handlers = [handler]
logger.propagate = False
logger.setLevel(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Uvicorn owns SIGTERM and drains requests before invoking lifespan cleanup.
    logger.info("startup", extra={"fields": {"environment": settings.environment}})
    yield
    r.close()
    logger.info("shutdown")


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        route = request.scope.get("route")
        logger.info("http_request", extra={"fields": {
            "request_id": request_id, "method": request.method,
            "route": route.path if route else "unmatched", "status": status,
            "ms": round((time.perf_counter() - started) * 1000, 2),
        }})


@app.exception_handler(RedisError)
async def redis_unavailable(request: Request, error: RedisError):
    logger.warning("redis_unavailable", extra={"fields": {"error_type": type(error).__name__}})
    return JSONResponse(
        status_code=503, content={"detail": "State service unavailable"},
        headers={"Retry-After": "1"},
    )


@app.exception_handler(Exception)
async def internal_error(request: Request, error: Exception):
    logger.error("request_failed", extra={"fields": {"error_type": type(error).__name__}})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    user_id: str | None = Field(default=None, max_length=128)

    @field_validator("question")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank")
        return value


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    if not redis_healthy():
        raise HTTPException(status_code=503, detail="Redis unavailable")
    return {"status": "ready"}


@app.post("/ask")
def ask(body: AskRequest, api_key: str = Depends(verify_api_key)):
    # This sync endpoint runs in FastAPI's thread pool, so the blocking mock
    # and Redis calls do not block the ASGI event loop.
    check_rate_limit(api_key)
    input_tokens = max(1, math.ceil(len(body.question) / 4))
    # All possible responses are bounded for the shipped mock. A real provider
    # must enforce a maximum output-token count matching the reservation.
    max_output_tokens = max(
        math.ceil(len(text) / 4) for texts in MOCK_RESPONSES.values() for text in texts
    )
    reservation = check_budget(input_tokens, max_output_tokens)
    try:
        answer = llm_ask(body.question)
    except Exception:
        release_budget(reservation)
        raise
    output_tokens = max(1, math.ceil(len(answer) / 4))
    cost = record_cost(input_tokens, output_tokens, reservation)
    return {
        "question": body.question, "answer": answer,
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, "cost_usd": cost},
    }
