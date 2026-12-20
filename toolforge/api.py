"""Local-only demonstration. No filesystem paths, user catalogs or URLs in requests."""

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .sandbox import CASES, TOOLS, predict, review


class RequestFields(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)


class Inspect(RequestFields):
    # Preserve the proposed JSON verbatim. Strip only to detect blank input.
    model_config = ConfigDict(str_strip_whitespace=False)
    text: str = Field(min_length=1, max_length=8192)

    @field_validator("text", "query")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Empty field")
        return value


class Query(RequestFields):
    retry: bool = False


def create_app(engine=None):
    lock = threading.Lock()

    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = engine
        if engine is None and (archive := os.getenv("TOOLFORGE_ARCHIVE")):
            from .model import Local

            app.state.engine = Local(archive)
        yield
        app.state.engine = None

    app = FastAPI(title="ToolForge", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # A raw input value may contain unencodable text or non-finite numbers.
        # Return field diagnostics without reflecting input, dynamic keys or context.
        errors = []
        for err in exc.errors():
            loc = [s for s in err["loc"] if s in ("body", "text", "query", "retry")]
            errors.append({"loc": loc, "type": err["type"]})
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(Path(__file__).with_name("index.html"))

    @app.get("/health")
    def health():
        return {"status": "ready", "model": app.state.engine is not None}

    @app.get("/catalog")
    def catalog():
        return {"tools": TOOLS, "cases": CASES}

    @app.post("/validate")
    def validate(body: Inspect):
        try:
            body.text.encode("utf-8")
            return review(body.query, body.text)
        except (ValueError, RecursionError, UnicodeError):
            raise HTTPException(422, "Invalid text") from None

    @app.post("/predict")
    def infer(body: Query):
        if app.state.engine is None:
            raise HTTPException(
                503, "Model disabled. Set TOOLFORGE_ARCHIVE and restart."
            )
        if not lock.acquire(blocking=False):
            raise HTTPException(429, "One generation at a time.")
        try:
            return predict(body.query, app.state.engine, body.retry)
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OverflowError,
            MemoryError,
            OSError,
        ):
            raise HTTPException(503, "Local inference failed") from None
        finally:
            lock.release()

    return app


app = create_app()
