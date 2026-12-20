"""Local-only demonstration. No filesystem paths, user catalogs or URLs in requests."""

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from .sandbox import CASES, TOOLS, predict, review


class Inspect(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=8192)


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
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
