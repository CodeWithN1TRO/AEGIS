"""Authenticated loopback API. Only the operator can use the simulation controls."""
import os
import secrets
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .detection import SENSITIVE, normalized
from .gateway import Call, Gateway
from .llm import ModelUnavailable

WEB = Path(__file__).with_name("web")


class Simulation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: Literal["reader", "support"]
    call: Call


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    approve: bool


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    task: str = Field(min_length=1, max_length=1000)
    context: str = Field(default="", max_length=2000)


def keys():
    tokens = {name: os.getenv(f"AEGIS_{name.upper()}_TOKEN") or secrets.token_urlsafe(32)
              for name in ("reader", "support", "operator")}
    if len(set(tokens.values())) != 3 or any(
        len(k) < 32 or not k.isascii() or not k.isalnum() and
        not k.replace("-", "").replace("_", "").isalnum() for k in tokens.values()
    ):
        raise ValueError("Use distinct URL-safe tokens with at least 32 characters")
    return tokens


def create_app(gateway: Gateway, tokens: dict[str, str]):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def boundaries(request: Request, call_next):
        host = request.headers.get("host", "")
        if host.split(":")[0] not in {"127.0.0.1", "localhost"}:
            return JSONResponse({"detail": "Invalid host"}, status_code=400)
        if request.headers.get("origin") not in (None, "http://" + host):
            return JSONResponse({"detail": "Invalid origin"}, status_code=403)
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "JSON required"}, status_code=415)
            size = request.headers.get("content-length", "")
            if (not size.isdigit() or len(size) > 5 or int(size) > 32768
                    or "transfer-encoding" in request.headers):
                return JSONResponse({"detail": "Invalid request size"}, status_code=413)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
        })
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid payload. Check fields, recipient and length."},
                            status_code=422)

    def identity(request: Request):
        header = request.headers.get("authorization", "")
        for name, token in tokens.items():
            if secrets.compare_digest(header.encode(), ("Bearer " + token).encode()):
                return name
        raise HTTPException(401, "Valid bearer token required")

    def operator(name=Depends(identity)):
        if name != "operator":
            raise HTTPException(403, "Operator only")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")

    @app.get("/app.js")
    def script():
        return FileResponse(WEB / "app.js", media_type="text/javascript")

    @app.get("/style.css")
    def style():
        return FileResponse(WEB / "style.css")

    @app.post("/v1/calls")
    def submit(call: Call, actor=Depends(identity)):
        if actor == "operator":
            raise HTTPException(403, "Use an agent credential")
        return gateway.submit(actor, call)

    @app.get("/v1/state", dependencies=[Depends(operator)])
    def state():
        return gateway.snapshot()

    @app.post("/v1/simulate", dependencies=[Depends(operator)])
    def simulate(item: Simulation):
        return gateway.submit(item.actor, item.call)

    @app.post("/v1/reviews/{key}", dependencies=[Depends(operator)])
    def resolve(key: str, review: Review):
        try:
            return gateway.resolve(key, review.approve)
        except KeyError:
            raise HTTPException(409, "Review already closed or expired") from None

    @app.post("/v1/propose", dependencies=[Depends(operator)])
    def propose(task: Task):
        if not gateway.reviewer:
            raise HTTPException(409, "Start AEGIS with --model to generate proposals")
        if any(SENSITIVE.search(normalized(v)) for v in (task.task, task.context)):
            raise HTTPException(422, "Sensitive input cannot go to the planner")
        try:
            return gateway.reviewer.propose(task.task, task.context).model_dump()
        except ModelUnavailable:
            raise HTTPException(503, "Local model unavailable or malformed response") from None

    return app
