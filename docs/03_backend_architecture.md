# Backend Architecture

## Tech Stack
The backend is a robust Python-based API server designed to orchestrate complex AI workflows:
- **Framework**: FastAPI (for high-performance async API endpoints)
- **AI Orchestration**: LangGraph (Stateful, multi-agent workflows)
- **LLM Integration**: LangChain & Google Gemini 2.5 Pro
- **Server**: Uvicorn

## Folder Structure
- `main.py`: The entry point for FastAPI. It exposes the REST endpoints and maintains a local dictionary (`sessions_db`) for session state tracking.
- `/agents/`: Contains the individual AI modules (Expert, Process, Calculation, Validation).
- `/agents/supervisor.py`: The core LangGraph state machine that routes traffic between the agents.

## How it works (The API)
When the frontend sends a `POST /api/chat`, it includes the `session_id`, the user's `message`, and any interactive selections (like `functional_unit`). 

1. **State Hydration**: `main.py` looks up the `session_id` in its memory to retrieve the current state of the conversation (which stage the user is at, what data they've provided).
2. **LangGraph Invocation**: The state is passed into the compiled LangGraph workflow (`app_graph.invoke(state)`).
3. **Response**: The graph returns the updated state, and `main.py` extracts the latest AI message to send back to the frontend.

## Advanced Error Handling
The backend uses advanced `try/catch` blocks inside the agent modules. If the connection to the Google Gemini API fails (e.g., missing API keys), the agents gracefully catch the error and return formatted "fallback" JSON payloads. This ensures the frontend doesn't crash and can still render interactive UI elements for testing purposes.
