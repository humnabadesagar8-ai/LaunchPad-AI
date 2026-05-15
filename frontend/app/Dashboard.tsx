"use client";

import { type CSSProperties, FormEvent, useMemo, useRef, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bot,
  ClipboardPen,
  Gauge,
  Radar,
  Rocket,
  Search,
  Sparkles,
  TerminalSquare,
  Zap
} from "lucide-react";

type WorkflowStage = "idle" | "search" | "analysis" | "strategy" | "done";

type ReasoningStep = {
  agent: string;
  message: string;
  metadata?: Record<string, unknown>;
};

type ProgressEvent = {
  stage: WorkflowStage;
  message: string;
};

type Competitor = {
  name: string;
  url?: string | null;
  upvotes?: number | null;
  positioning: string;
  feature_gaps: string[];
};

type AnalyzeResponse = {
  competitor_analysis: {
    competitors: Competitor[];
    audience: string;
    market_gaps: string[];
    opportunity_summary: string;
  };
  marketing_copy: {
    tagline: string;
    makers_comment: string;
    launch_sequence: string[];
    channels: string[];
  };
  predicted_success_score: number;
  reasoning_steps: ReasoningStep[];
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const stages: Array<{ id: WorkflowStage; label: string }> = [
  { id: "search", label: "Search" },
  { id: "analysis", label: "Analysis" },
  { id: "strategy", label: "Strategy" }
];

const initialPrompt =
  "An AI workspace that helps founders analyze Product Hunt competitors and generate launch copy.";

const emptySteps: ReasoningStep[] = [
  {
    agent: "System",
    message: "Live Thinking Process is idle. Submit a product to wake the agents."
  }
];

export default function Dashboard() {
  const [product, setProduct] = useState(initialPrompt);
  const [steps, setSteps] = useState<ReasoningStep[]>(emptySteps);
  const [stage, setStage] = useState<WorkflowStage>("idle");
  const [stageMessage, setStageMessage] = useState("Ready for a launch brief.");
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [isThinking, setIsThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const streamRef = useRef<EventSource | null>(null);

  const status = useMemo(() => {
    if (isThinking) {
      return "Agents streaming";
    }
    if (result) {
      return "Analysis ready";
    }
    return "Ready";
  }, [isThinking, result]);

  function appendStep(step: ReasoningStep) {
    setSteps((current) => [...current, step]);
  }

  function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedProduct = product.trim();
    if (trimmedProduct.length < 8 || isThinking) {
      return;
    }

    streamRef.current?.close();
    setIsThinking(true);
    setError(null);
    setResult(null);
    setStage("search");
    setStageMessage("Connecting to the agent stream.");
    setSteps([
      {
        agent: "Dashboard",
        message: "Opening real-time stream to http://localhost:8000."
      }
    ]);

    const source = new EventSource(
      `${API_BASE}/api/analyze/stream?query=${encodeURIComponent(trimmedProduct)}`
    );
    streamRef.current = source;

    source.addEventListener("progress", (message) => {
      const parsed = JSON.parse((message as MessageEvent).data) as ProgressEvent;
      setStage(parsed.stage);
      setStageMessage(parsed.message);
    });

    source.addEventListener("step", (message) => {
      const parsed = JSON.parse((message as MessageEvent).data) as ReasoningStep;
      appendStep(parsed);
    });

    source.addEventListener("result", (message) => {
      const parsed = JSON.parse((message as MessageEvent).data) as AnalyzeResponse;
      setResult(parsed);
      setStage("done");
      setStageMessage("Launch intelligence package is ready.");
      appendStep({
        agent: "Agent Strategist",
        message: "Final launch strategy, competitor analysis, and score are ready."
      });
      setIsThinking(false);
    });

    source.addEventListener("agent_error", (message) => {
      const parsed = tryParseStep((message as MessageEvent).data);
      const fallback = "The backend reported a recoverable stream error.";
      setError(parsed?.message ?? fallback);
      setStage("idle");
      setStageMessage("Stream recovered with an error.");
      appendStep(parsed ?? { agent: "System", message: fallback });
      setIsThinking(false);
      source.close();
    });

    source.addEventListener("done", () => {
      setIsThinking(false);
      source.close();
      streamRef.current = null;
    });

    source.onerror = () => {
      setError("Could not reach FastAPI at http://localhost:8000. Start the backend and retry.");
      setStage("idle");
      setStageMessage("Backend connection closed.");
      appendStep({
        agent: "System",
        message: "Connection closed before the agent workflow returned a final result."
      });
      setIsThinking(false);
      source.close();
      streamRef.current = null;
    };
  }

  return (
    <main className="shell">
      <div className="mesh-gradient" aria-hidden="true" />

      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <Rocket size={22} />
          </div>
          <div>
            <p className="eyebrow">Product Hunt Intelligence</p>
            <h1>LaunchPad AI</h1>
          </div>
        </div>
        <div className="status-pill">
          <Activity size={16} />
          {status}
        </div>
      </header>

      <WorkflowStepper activeStage={stage} message={stageMessage} />

      <section className="hero-grid">
        <section className="command-panel glass-panel">
          <div className="section-title">
            <Sparkles size={18} />
            <span>Launch Brief</span>
          </div>
          <h2>Research faster. Decide sharper. Launch with signal.</h2>

          <form className="input-wrap" onSubmit={analyze}>
            <textarea
              aria-label="Product URL or description"
              value={product}
              onChange={(event) => setProduct(event.target.value)}
              placeholder="Paste a Product Hunt URL or describe your startup..."
            />
            <button className="primary-button" type="submit" disabled={isThinking}>
              {isThinking ? <Bot size={18} /> : <Search size={18} />}
              <span>{isThinking ? "Agents Thinking" : "Analyze Launch"}</span>
            </button>
          </form>
        </section>

        <LiveThinkingProcess steps={steps} error={error} isThinking={isThinking} />
      </section>

      <section className="results-grid">
        <ScoreGauge score={result?.predicted_success_score ?? 0} hasResult={Boolean(result)} />
        <ResultCards result={result} />
      </section>
    </main>
  );
}

function WorkflowStepper({
  activeStage,
  message
}: {
  activeStage: WorkflowStage;
  message: string;
}) {
  const activeIndex =
    activeStage === "done" ? stages.length : stages.findIndex((item) => item.id === activeStage) + 1;

  return (
    <section className="stepper glass-panel" aria-label="Agent progress">
      <div className="stepper-track">
        {stages.map((item, index) => {
          const complete = activeIndex > index;
          const active = item.id === activeStage;

          return (
            <div className={complete ? "stepper-item complete" : "stepper-item"} key={item.id}>
              <div className={active ? "stepper-dot active" : "stepper-dot"}>
                {index + 1}
              </div>
              <span>{item.label}</span>
            </div>
          );
        })}
      </div>
      <p>{message}</p>
    </section>
  );
}

function LiveThinkingProcess({
  steps,
  error,
  isThinking
}: {
  steps: ReasoningStep[];
  error: string | null;
  isThinking: boolean;
}) {
  return (
    <aside className="thinking-panel glass-panel" aria-live="polite">
      <div className="section-title">
        <TerminalSquare size={18} />
        <span>Live Thinking Process</span>
        <span className={isThinking ? "pulse-dot active" : "pulse-dot"} />
      </div>

      <div className="log-window">
        {steps.map((step, index) => (
          <div className="log-line" key={`${step.agent}-${index}`}>
            <span className="log-agent">{step.agent}</span>
            <span className="log-message">{step.message}</span>
          </div>
        ))}
        {error ? (
          <div className="log-line error">
            <span className="log-agent">System</span>
            <span className="log-message">{error}</span>
          </div>
        ) : null}
      </div>
    </aside>
  );
}

function ScoreGauge({ score, hasResult }: { score: number; hasResult: boolean }) {
  const scoreStyle = {
    "--score": `${score}%`,
    "--rotation": `${Math.max(0, Math.min(score, 100)) * 1.8 - 90}deg`
  } as CSSProperties;

  return (
    <motion.article
      className="score-card glass-panel tilt-card"
      style={scoreStyle}
      whileHover={{ rotateX: -3, rotateY: 4, y: -6 }}
      transition={{ type: "spring", stiffness: 260, damping: 20 }}
    >
      <div className="section-title">
        <Gauge size={18} />
        <span>Predicted Launch Success Score</span>
      </div>
      <div className={hasResult ? "gauge ready" : "gauge"}>
        <div className="gauge-arc" />
        <div className="gauge-needle" />
        <div className="gauge-center">
          <strong>{hasResult ? score : "--"}</strong>
          <span>/100</span>
        </div>
      </div>
      <p className="muted">
        {hasResult
          ? "Calculated from competitor demand, clarity of market gaps, and launch-channel fit."
          : "The gauge activates when the Strategist finishes the launch plan."}
      </p>
    </motion.article>
  );
}

function ResultCards({ result }: { result: AnalyzeResponse | null }) {
  if (!result) {
    return (
      <section className="analysis-stack">
        <motion.article
          className="empty-state glass-panel tilt-card"
          whileHover={{ rotateX: -2, rotateY: 3, y: -5 }}
          transition={{ type: "spring", stiffness: 260, damping: 20 }}
        >
          <Radar size={24} />
          <h3>Competitor analysis will appear here.</h3>
          <p className="muted">
            The Researcher scans Product Hunt-style competitors while the
            Strategist prepares angles in parallel.
          </p>
        </motion.article>
      </section>
    );
  }

  return (
    <section className="analysis-stack">
      <motion.article
        className="glass-panel result-card tilt-card"
        initial={{ opacity: 0, y: 22 }}
        animate={{ opacity: 1, y: 0 }}
        whileHover={{ rotateX: -3, rotateY: 4, y: -6 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
      >
        <div className="card-header">
          <BarChart3 size={20} />
          <h3>Competitor Analysis</h3>
        </div>
        <p className="lede">{result.competitor_analysis.opportunity_summary}</p>

        <div className="competitor-list">
          {result.competitor_analysis.competitors.map((competitor, index) => (
            <motion.div
              className="competitor"
              key={`${competitor.name}-${index}`}
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              whileHover={{ scale: 1.015 }}
              transition={{ delay: 0.08 * index, duration: 0.35 }}
            >
              <div className="competitor-top">
                <h4>{competitor.name}</h4>
                <span>{competitor.upvotes ?? "?"} upvotes</span>
              </div>
              <p>{competitor.positioning}</p>
              <div className="gap-list">
                {competitor.feature_gaps.map((gap) => (
                  <span key={gap}>{gap}</span>
                ))}
              </div>
            </motion.div>
          ))}
        </div>
      </motion.article>

      <motion.article
        className="glass-panel result-card tilt-card"
        initial={{ opacity: 0, y: 22 }}
        animate={{ opacity: 1, y: 0 }}
        whileHover={{ rotateX: -3, rotateY: -4, y: -6 }}
        transition={{ delay: 0.12, duration: 0.45, ease: "easeOut" }}
      >
        <div className="card-header">
          <ClipboardPen size={20} />
          <h3>Strategist Output</h3>
        </div>
        <p className="tagline">{result.marketing_copy.tagline}</p>
        <div className="makers-comment">{result.marketing_copy.makers_comment}</div>

        <div className="strategy-grid">
          <div>
            <h4>Launch Sequence</h4>
            <ol className="sequence">
              {result.marketing_copy.launch_sequence.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ol>
          </div>
          <div>
            <h4>Channels</h4>
            <div className="channel-list">
              {result.marketing_copy.channels.map((channel) => (
                <span key={channel}>{channel}</span>
              ))}
            </div>
          </div>
        </div>
      </motion.article>

      <motion.article
        className="glass-panel result-card audience-card tilt-card"
        initial={{ opacity: 0, y: 22 }}
        animate={{ opacity: 1, y: 0 }}
        whileHover={{ rotateX: -2, rotateY: 3, y: -5 }}
        transition={{ delay: 0.2, duration: 0.45, ease: "easeOut" }}
      >
        <div className="card-header">
          <Zap size={20} />
          <h3>Audience Fit</h3>
        </div>
        <p className="lede">{result.competitor_analysis.audience}</p>
        <div className="gap-list">
          {result.competitor_analysis.market_gaps.map((gap) => (
            <span key={gap}>{gap}</span>
          ))}
        </div>
      </motion.article>
    </section>
  );
}

function tryParseStep(raw: string): ReasoningStep | null {
  try {
    return JSON.parse(raw) as ReasoningStep;
  } catch {
    return null;
  }
}
