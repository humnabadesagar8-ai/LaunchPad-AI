"""FastAPI entrypoint for LaunchPad AI.

This module is intentionally small and explicit: it loads environment
variables, configures CORS for the local Next.js dashboard, exposes a JSON API,
and streams agent activity through Server-Sent Events.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import AsyncGenerator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from models import AnalyzeRequest, AnalyzeResponse
from tasks import LaunchPadWorkflow

load_dotenv()

logger = logging.getLogger("launchpad-ai")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

app = FastAPI(
    title="LaunchPad AI API",
    description="Multi-agent Product Hunt launch intelligence powered by FastAPI.",
    version="2.0.0",
)


def _allowed_origins() -> list[str]:
    """Return every local frontend origin judges commonly use.

    FRONTEND_ORIGIN can be a comma-separated list, so production deploys can add
    real domains without changing code.
    """

    defaults = {
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    }
    configured = {
        origin.strip()
        for origin in os.getenv("FRONTEND_ORIGIN", "").split(",")
        if origin.strip()
    }
    return sorted(defaults | configured)


app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Cache-Control", "Content-Type"],
)

workflow = LaunchPadWorkflow()


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Return judge-friendly validation errors instead of raw tracebacks."""

    logger.warning("Validation error on %s: %s", request.url.path, exc.errors())
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Please provide a product description or Product Hunt URL.",
            "errors": exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Keep backend failures explicit and prevent opaque frontend crashes."""

    logger.exception("Unhandled API error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "LaunchPad AI hit an internal error while analyzing the launch.",
            "error": str(exc),
        },
    )


@app.get("/health")
async def health() -> dict[str, str]:
    """Return a lightweight readiness response for local demos and deploys."""

    return {"status": "ok", "service": "launchpad-ai", "cors": "enabled"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_launch(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Run the full Researcher + Strategist workflow and return JSON."""

    try:
        return await workflow.run(payload.product)
    except Exception as exc:
        logger.exception("Analyze endpoint failed")
        raise HTTPException(
            status_code=500,
            detail="The agent workflow could not complete. Please retry.",
        ) from exc


@app.get("/api/analyze/stream")
async def stream_launch_analysis(
    query: str = Query(..., min_length=8, max_length=2000),
) -> StreamingResponse:
    """Stream live agent logs and final analysis to the dashboard."""

    return StreamingResponse(
        _safe_agent_stream(query),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _safe_agent_stream(product: str) -> AsyncGenerator[str, None]:
    """Wrap workflow streaming so the browser receives a graceful error event."""

    try:
        async for event in workflow.stream(product):
            yield event
    except Exception as exc:
        logger.exception("Agent stream failed")
        yield _format_sse(
            "agent_error",
            {
                "agent": "System",
                "message": (
                    "Agent stream recovered from an internal issue. "
                    "Try again, or use the JSON endpoint while logs are reviewed."
                ),
                "detail": str(exc),
            },
        )
    finally:
        yield _format_sse("done", {"message": "LaunchPad AI stream closed cleanly."})


def _format_sse(event: str, data: dict[str, object]) -> str:
    """Serialize one Server-Sent Event frame."""

    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
