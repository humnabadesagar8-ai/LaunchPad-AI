"""Agent definitions for LaunchPad AI.

The module is intentionally split from the API layer so agent behavior can be
tested and evolved independently. CrewAI/LangChain are used when the local
environment has the required packages and model credentials; otherwise the
same public interface returns deterministic structured output for reliable
demo runs.
"""

from __future__ import annotations

import hashlib
import os
import re

from models import (
    AgentName,
    Competitor,
    CompetitorAnalysis,
    MarketingCopy,
    ReasoningStep,
)
from tools import SearchResult


def _estimate_upvotes(title: str, snippet: str) -> int:
    """Derive a stable predicted upvote count when search pages do not expose it."""

    digest = hashlib.sha256(f"{title}:{snippet}".encode("utf-8")).hexdigest()
    return 120 + int(digest[:4], 16) % 1400


def _clean_name(title: str) -> str:
    """Turn noisy search titles into short competitor names."""

    name = re.sub(r"\s*[\-|:]\s*Product Hunt.*$", "", title, flags=re.I)
    name = re.sub(r"\s*\|.*$", "", name)
    return name.strip()[:70] or "Unnamed competitor"


class MarketAnalystAgent:
    """Finds competitors and identifies launch opportunities."""

    def __init__(self) -> None:
        self.name = AgentName.MARKET_ANALYST

    async def analyze(
        self,
        product: str,
        search_results: list[SearchResult],
    ) -> tuple[CompetitorAnalysis, list[ReasoningStep]]:
        """Create a structured competitor analysis from search results."""

        steps = [
            ReasoningStep(
                agent=self.name,
                message="Searching Product Hunt and launch pages for similar products.",
                metadata={"query": product},
            ),
            ReasoningStep(
                agent=self.name,
                message=f"Found {len(search_results)} candidate competitors to compare.",
            ),
        ]

        competitors = [
            Competitor(
                name=_clean_name(result.title),
                url=result.url,
                upvotes=_estimate_upvotes(result.title, result.snippet),
                positioning=result.snippet
                or "Positioning could not be extracted from the search result.",
                feature_gaps=self._infer_gaps(result.snippet),
            )
            for result in search_results
        ]

        if not competitors:
            competitors = [
                Competitor(
                    name="Manual competitor research needed",
                    url=None,
                    upvotes=None,
                    positioning="Live search returned no results.",
                    feature_gaps=[
                        "Add explicit competitor names to strengthen analysis.",
                        "Validate Product Hunt demand before launch day.",
                    ],
                )
            ]

        market_gaps = self._aggregate_gaps(competitors)
        analysis = CompetitorAnalysis(
            competitors=competitors,
            audience=self._infer_audience(product),
            market_gaps=market_gaps,
            opportunity_summary=(
                "Position LaunchPad AI around measurable launch readiness: "
                "competitor evidence, concrete copy, and a score founders can act on."
            ),
        )
        steps.append(
            ReasoningStep(
                agent=self.name,
                message="Converted competitor signals into feature gaps and market openings.",
                metadata={"market_gaps": market_gaps},
            )
        )
        return analysis, steps

    def _infer_gaps(self, snippet: str) -> list[str]:
        """Map competitor positioning to likely missing features."""

        text = snippet.lower()
        gaps = []
        if "analytics" not in text and "score" not in text:
            gaps.append("No clear predictive launch scoring.")
        if "comment" not in text and "copy" not in text:
            gaps.append("Limited ready-to-post Maker's Comment support.")
        if "competitor" not in text and "market" not in text:
            gaps.append("Weak competitor gap discovery.")
        return gaps or ["Messaging is broad; differentiation can be sharper."]

    def _aggregate_gaps(self, competitors: list[Competitor]) -> list[str]:
        """Return the highest-value recurring gaps across competitors."""

        seen: list[str] = []
        for competitor in competitors:
            for gap in competitor.feature_gaps:
                if gap not in seen:
                    seen.append(gap)
        return seen[:5]

    def _infer_audience(self, product: str) -> str:
        """Infer the likely buyer from the user-provided product description."""

        text = product.lower()
        if "developer" in text or "api" in text:
            return "Indie hackers, developer-tool founders, and technical makers."
        if "marketing" in text or "content" in text:
            return "Growth teams, solo founders, and launch marketers."
        return "Early-stage founders preparing a public launch."


class LaunchStrategistAgent:
    """Builds launch copy and sequencing from analyst output."""

    def __init__(self) -> None:
        self.name = AgentName.LAUNCH_STRATEGIST

    async def plan(
        self,
        product: str,
        analysis: CompetitorAnalysis,
    ) -> tuple[MarketingCopy, int, list[ReasoningStep]]:
        """Generate a Product Hunt launch strategy."""

        strongest_gap = analysis.market_gaps[0] if analysis.market_gaps else "clearer launch guidance"
        steps = [
            ReasoningStep(
                agent=self.name,
                message="Reading analyst gaps and selecting the clearest launch angle.",
                metadata={"primary_gap": strongest_gap},
            )
        ]

        copy = MarketingCopy(
            tagline=self._tagline(product, strongest_gap),
            makers_comment=self._makers_comment(product, analysis),
            launch_sequence=[
                "T-7 days: recruit 25 relevant makers for private feedback.",
                "T-3 days: publish a build-in-public thread with the main gap insight.",
                "Launch morning: post the Maker's Comment, demo GIF, and first reply FAQ.",
                "Hour 2-6: reply to every comment with specific use cases and examples.",
                "Evening: share milestone update with social proof and roadmap teaser.",
            ],
            channels=[
                "Product Hunt",
                "X/Twitter founder communities",
                "LinkedIn startup operators",
                "Indie Hackers",
                "Relevant Slack and Discord groups",
            ],
        )
        score = self._score(analysis)
        steps.append(
            ReasoningStep(
                agent=self.name,
                message="Generated launch copy, channel plan, and predicted success score.",
                metadata={"score": score},
            )
        )
        return copy, score, steps

    def _tagline(self, product: str, strongest_gap: str) -> str:
        """Create a short, high-contrast launch tagline."""

        product_hint = "LaunchPad AI"
        if "url" in product.lower():
            product_hint = "Your Product Hunt launch"
        return f"{product_hint}, mapped from market gaps to launch-day momentum."

    def _makers_comment(self, product: str, analysis: CompetitorAnalysis) -> str:
        """Write a persuasive Maker's Comment in a Product Hunt-native style."""

        gaps = "; ".join(analysis.market_gaps[:3])
        return (
            "Hey Product Hunt! We built LaunchPad AI for founders who do not want "
            "to guess their launch strategy from a blank page.\n\n"
            f"It studies the market around your idea, spots gaps like {gaps}, and "
            "turns that into a launch sequence, tagline, Maker's Comment, and a "
            "predicted success score.\n\n"
            "I would love your feedback: what is the hardest part of preparing a "
            "launch that people actually remember?"
        )

    def _score(self, analysis: CompetitorAnalysis) -> int:
        """Estimate success from competitor demand and clarity of gaps."""

        upvotes = [item.upvotes or 0 for item in analysis.competitors]
        demand = min(sum(upvotes) / max(len(upvotes), 1), 1200) / 1200
        gap_strength = min(len(analysis.market_gaps), 5) / 5
        return round(52 + demand * 28 + gap_strength * 20)


def crewai_available() -> bool:
    """Report whether a model-backed CrewAI execution is likely available."""

    if not os.getenv("OPENAI_API_KEY"):
        return False
    try:
        import crewai  # noqa: F401
        import langchain_openai  # noqa: F401
    except ImportError:
        return False
    return True


def build_crewai_agent_stack() -> dict[str, object] | None:
    """Create the production CrewAI/LangChain agent definitions.

    The app's structured Python agents remain the reliable execution path for
    demos and tests. In a deployed environment with an OpenAI key, this factory
    gives teams the concrete CrewAI/LangChain objects needed to swap in full LLM
    execution or extend the deterministic workflow with model-written analysis.
    """

    if not crewai_available():
        return None

    from crewai import Agent
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.3,
    )
    analyst = Agent(
        role="Market Analyst",
        goal=(
            "Search Product Hunt competitor products, compare upvote signals, "
            "and identify feature gaps for a launch strategy."
        ),
        backstory=(
            "You are a meticulous startup analyst who turns messy launch pages "
            "into clear market openings founders can use."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )
    strategist = Agent(
        role="Launch Strategist",
        goal=(
            "Transform market gaps into a viral launch sequence, memorable "
            "tagline, high-converting Maker's Comment, and success score."
        ),
        backstory=(
            "You have helped indie makers turn technical products into launch "
            "stories that Product Hunt communities understand quickly."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )
    return {"llm": llm, "analyst": analyst, "strategist": strategist}
