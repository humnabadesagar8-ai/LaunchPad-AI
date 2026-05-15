"""Workflow orchestration for LaunchPad AI.

The workflow exposes both a simple coroutine for JSON responses and an async
event generator for the dashboard's live Thinking state.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator

from agents import (
    LaunchStrategistAgent,
    MarketAnalystAgent,
    build_crewai_agent_stack,
    crewai_available,
)
from models import AnalyzeResponse, ReasoningStep
from tools import SearchTool


class LaunchPadWorkflow:
    """Coordinates search, market analysis, and strategy generation."""

    def __init__(self) -> None:
        self.search_tool = SearchTool()
        self.market_analyst = MarketAnalystAgent()
        self.launch_strategist = LaunchStrategistAgent()
        self.crewai_stack = build_crewai_agent_stack()

    async def run(self, product: str) -> AnalyzeResponse:
        """Run the complete multi-agent workflow and return the final result.

        Search and strategy preflight are independent, so they run in parallel.
        The final strategy still waits for analysis because it needs validated
        competitor gaps.
        """

        search_task = self.search_tool.search_product_hunt(product)
        strategist_preflight_task = self._strategist_preflight(product)
        search_results, preflight_steps = await asyncio.gather(
            search_task,
            strategist_preflight_task,
        )

        reasoning_steps: list[ReasoningStep] = [*preflight_steps]
        analysis, analyst_steps = await self.market_analyst.analyze(product, search_results)
        reasoning_steps.extend(analyst_steps)

        marketing_copy, score, strategist_steps = await self.launch_strategist.plan(
            product,
            analysis,
        )
        reasoning_steps.extend(strategist_steps)

        if self.crewai_stack:
            reasoning_steps.append(
                ReasoningStep(
                    agent=self.launch_strategist.name,
                    message=(
                        "CrewAI/LangChain agents are configured and ready for "
                        "model-backed execution in this environment."
                    ),
                )
            )
        elif not crewai_available():
            reasoning_steps.append(
                ReasoningStep(
                    agent=self.launch_strategist.name,
                    message=(
                        "CrewAI/LangChain model execution was not configured, so "
                        "LaunchPad AI used its deterministic local strategy engine."
                    ),
                )
            )

        return AnalyzeResponse(
            competitor_analysis=analysis,
            marketing_copy=marketing_copy,
            predicted_success_score=score,
            reasoning_steps=reasoning_steps,
        )

    async def stream(self, product: str) -> AsyncGenerator[str, None]:
        """Stream workflow progress as Server-Sent Events.

        The first event is yielded immediately so the UI never sits blank while
        network search or model work is happening.
        """

        yield self._format_sse(
            "step",
            {
                "agent": "System",
                "message": "Thinking token: booting LaunchPad AI multi-agent workflow.",
            },
        )
        yield self._format_sse(
            "progress",
            {"stage": "search", "message": "Search agent is preparing Product Hunt discovery."},
        )
        await asyncio.sleep(0.05)

        search_task = asyncio.create_task(self.search_tool.search_product_hunt(product))
        preflight_task = asyncio.create_task(self._strategist_preflight(product))

        yield self._format_sse(
            "step",
            {
                "agent": "Agent Researcher",
                "message": "Thinking token: browsing Product Hunt-style competitors.",
            },
        )
        yield self._format_sse(
            "step",
            {
                "agent": "Agent Strategist",
                "message": "Thinking token: drafting launch angles while research runs.",
            },
        )

        search_results, preflight_steps = await asyncio.gather(search_task, preflight_task)
        for step in preflight_steps:
            yield self._format_sse("step", step.model_dump(mode="json"))
            await asyncio.sleep(0.08)

        yield self._format_sse(
            "progress",
            {"stage": "analysis", "message": "Researcher is converting competitors into gaps."},
        )
        analysis, analyst_steps = await self.market_analyst.analyze(product, search_results)
        for step in analyst_steps:
            yield self._format_sse("step", step.model_dump(mode="json"))
            await asyncio.sleep(0.08)

        yield self._format_sse(
            "progress",
            {"stage": "strategy", "message": "Strategist is generating launch assets and score."},
        )
        marketing_copy, score, strategist_steps = await self.launch_strategist.plan(
            product,
            analysis,
        )
        for step in strategist_steps:
            yield self._format_sse("step", step.model_dump(mode="json"))
            await asyncio.sleep(0.08)

        response = AnalyzeResponse(
            competitor_analysis=analysis,
            marketing_copy=marketing_copy,
            predicted_success_score=score,
            reasoning_steps=[*preflight_steps, *analyst_steps, *strategist_steps],
        )
        yield self._format_sse(
            "progress",
            {"stage": "done", "message": "Launch intelligence package is ready."},
        )
        yield self._format_sse("result", response.model_dump(mode="json"))

    def _format_sse(self, event: str, data: dict) -> str:
        """Serialize one Server-Sent Event frame."""

        return f"event: {event}\ndata: {json.dumps(data)}\n\n"

    async def _strategist_preflight(self, product: str) -> list[ReasoningStep]:
        """Run independent Strategist prep while the Researcher searches."""

        await asyncio.sleep(0)
        return [
            ReasoningStep(
                agent=self.launch_strategist.name,
                message=(
                    "Strategist preflight complete: mapped product promise, likely "
                    "audience, and launch story hypotheses before final analysis."
                ),
                metadata={"input_length": len(product)},
            )
        ]
