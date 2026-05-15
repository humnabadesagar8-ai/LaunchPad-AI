"""Typed contracts for LaunchPad AI.

The Pydantic models keep the API, agent workflow, and frontend aligned. They
also make responses self-documenting for hackathon judges reviewing the code.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class AgentName(str, Enum):
    """Names used by the backend and streamed UI events."""

    MARKET_ANALYST = "Market Analyst"
    LAUNCH_STRATEGIST = "Launch Strategist"


class AnalyzeRequest(BaseModel):
    """Input accepted by the launch analysis endpoint."""

    product: str = Field(
        ...,
        min_length=8,
        max_length=2000,
        description="Product Hunt URL or plain-language product description.",
    )


class Competitor(BaseModel):
    """A competing Product Hunt-style product discovered by the analyst."""

    name: str
    url: str | None = None
    upvotes: int | None = None
    positioning: str
    feature_gaps: list[str] = Field(default_factory=list)


class CompetitorAnalysis(BaseModel):
    """Structured market research output from the Market Analyst agent."""

    competitors: list[Competitor]
    audience: str
    market_gaps: list[str]
    opportunity_summary: str


class MarketingCopy(BaseModel):
    """Structured launch plan output from the Launch Strategist agent."""

    tagline: str
    makers_comment: str
    launch_sequence: list[str]
    channels: list[str]


class ReasoningStep(BaseModel):
    """A single reasoning event shown in the dashboard Thinking state."""

    agent: AgentName
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalyzeResponse(BaseModel):
    """Final response returned by the workflow."""

    competitor_analysis: CompetitorAnalysis
    marketing_copy: MarketingCopy
    predicted_success_score: int = Field(..., ge=0, le=100)
    reasoning_steps: list[ReasoningStep]


class StreamEvent(BaseModel):
    """Server-Sent Event payload for real-time dashboard updates."""

    event: str
    data: dict[str, Any]
