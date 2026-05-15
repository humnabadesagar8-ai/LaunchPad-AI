# LaunchPad AI

LaunchPad AI is a production-minded multi-agent app for planning Product Hunt launches. The FastAPI backend coordinates two agents:

- **Market Analyst**: searches for similar Product Hunt competitors, studies positioning signals, and highlights feature gaps.
- **Launch Strategist**: turns the market analysis into a tagline, Maker's Comment, launch sequence, and predicted success score.

The app includes a dark Next.js dashboard with real-time agent reasoning streamed over Server-Sent Events.

## Project Structure

```text
backend/
  agents.py        # Agent definitions and model-backed/fallback execution
  main.py          # FastAPI app and API routes
  models.py        # Pydantic contracts shared by routes and agents
  tasks.py         # Workflow orchestration and event streaming
  tools.py         # DuckDuckGo/Serper search integration
frontend/
  app/             # Next.js dashboard
  package.json
```

## Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Optional environment variables:

```bash
OPENAI_API_KEY=...
SERPER_API_KEY=...
FRONTEND_ORIGIN=http://localhost:3000
```

If `SERPER_API_KEY` is absent, the backend uses DuckDuckGo search. If no LLM key is present or CrewAI/LangChain cannot initialize, LaunchPad AI falls back to deterministic analysis so the demo remains runnable.

## Frontend Setup

```bash
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:3000`.

## API

- `POST /api/analyze`: runs the workflow and returns JSON.
- `GET /api/analyze/stream?query=...`: streams reasoning events and a final result for the dashboard.
- `GET /health`: lightweight health check.
