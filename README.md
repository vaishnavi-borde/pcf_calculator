# PCF AI Consultant Platform

An enterprise-grade **Product Carbon Footprint (PCF) AI Consultant** web application designed to calculate, audit, and analyze product lifecycle greenhouse gas (GHG) emissions in alignment with **ISO 14067** and the **GHG Protocol Product Standard**.

Instead of manual spreadsheet modeling, users interact with a guided conversational AI workspace backed by a stateful **LangGraph** workflow, authoritative multi-region emission factor datasets, strict domain and unit validation, and a deterministic calculation engine.

---

## Table of Contents

1. [Key Capabilities](#key-capabilities)
2. [Languages & Technology Stack](#languages--technology-stack)
3. [System Architecture & AI Workflow](#system-architecture--ai-workflow)
4. [Emission Factor Datasets & Data Quality](#emission-factor-datasets--data-quality)
5. [Project Directory Structure](#project-directory-structure)
6. [API Reference](#api-reference)
7. [Database Schema](#database-schema)
8. [Local Setup & Running the Project](#local-setup--running-the-project)
9. [Testing](#testing)
10. [Additional Documentation](#additional-documentation)

---

## Key Capabilities

- **Conversational Product Classification**: Identifies products, resolves ambiguity via structured clarification questions, and derives physical material, manufacturing, use-phase, and end-of-life profiles.
- **System Boundary & Functional Unit Enforcement**: Supports `Cradle-to-Gate`, `Cradle-to-Grave`, and custom functional units while filtering lifecycle stages to match the chosen boundary.
- **Three Data Acquisition Strategies**:
  - `combination` (**Combination / Staged**): Prioritizes primary supplier data, then fills gaps with validated secondary datasets and strictly checked proxy/AI fallback.
  - `manual` (**Manual Primary Only**): Requires primary supplier factors or measured emissions.
  - `secondary` (**Secondary Benchmarks**): Uses staged secondary benchmark datasets across all required activities.
- **Semantic & Domain Safeguards**: Prevents cross-domain mismatches (e.g., semiconductor silicon wafers vs. food products, or primary manufacturing vs. recycling/disposal), checks unit dimensionality, and verifies geographic/lifecycle boundaries.
- **Provenance & Calculation Eligibility**: Separately tracks factor origin (`PRIMARY_SUPPLIER`, `STAGED_DATASET`, `BENCHMARK_PROXY`, `AI_ESTIMATED`, `UNRESOLVED`), source citation, geographic applicability, confidence, and compliance (`VALIDATED_PCF` vs. `PROVISIONAL_PCF` vs. `DEMO_CALCULATED`).
- **Deterministic Calculation & Lifecycle Aggregation**: Converts compatible units deterministically (`CalculationEngine`) and aggregates CO2e totals and hotspot percentages per lifecycle stage.
- **Persistent Workspace**: Stores user conversations, workflow checkpoints, and generated PCF reports in PostgreSQL with Firebase Authentication.

---

## Languages & Technology Stack

### Languages Used

| Language | Usage |
| :--- | :--- |
| **Python 3.13** | Backend REST API, LangGraph state machine, Gemini/Tavily adapters, dataset parsers, factor matching engine, unit conversion, deterministic PCF math, and `pytest` test suite |
| **TypeScript 5** | Frontend application state, API integration (`axios`), Firebase auth context, and strictly typed data contracts |
| **TSX / JSX (React 19)** | Next.js App Router pages and interactive chat/workflow/results UI components |
| **CSS (Tailwind CSS v4)** | Responsive enterprise dark/light styling via `@tailwindcss/postcss` and CSS variables (`globals.css`) |
| **SQL (PostgreSQL + pgvector)** | Relational persistence and vector-enabled schema managed via SQLAlchemy ORM and Alembic migrations |
| **YAML / JSON / PowerShell** | Docker Compose orchestration, staged emission factor stores, and Windows/Unix development scripts |

### Backend Stack (`backend/`)

- **Web Framework & Server**: `fastapi`, `uvicorn`
- **AI Orchestration**: `langgraph`, `langchain-core`
- **LLM & External Search**: `google-genai` (configured with `gemini-3.1-flash-lite` primary and `gemini-3.5-flash-lite` fallback), `tavily-python` (optional live web retrieval)
- **Database & Migrations**: `sqlalchemy`, `alembic`, `psycopg2-binary`, `pgvector` (configured for Neon PostgreSQL)
- **Validation & Settings**: `pydantic`, `pydantic-settings`, `python-dotenv`
- **Authentication**: `firebase-admin`
- **Dataset Parsing & HTTP**: `pandas`, `openpyxl`, `pypdf`, `httpx`
- **Testing**: `pytest`

### Frontend Stack (`frontend/`)

- **Framework**: `next` (`16.3.6`, App Router + Turbopack, standalone output with `/api/*` rewrite to FastAPI)
- **UI Runtime**: `react` (`19.2.8`), `react-dom` (`19.2.8`)
- **Styling & UI Primitives**: `tailwindcss` (`^4`), `@tailwindcss/postcss`, `@radix-ui/react-slot`, `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`, `framer-motion`
- **Charts & Flow Diagrams**: `recharts` (`^3.10.1`), `@xyflow/react` (`^12.12.0`)
- **Auth & Networking**: `firebase`, `react-firebase-hooks`, `axios`
- **Linting**: `eslint` (`^9`), `eslint-config-next`

---

## System Architecture & AI Workflow

The backend orchestrates each calculation through a compiled **LangGraph** `StateGraph` (`backend/app/services/workflow/graph.py`) using a shared `PCFState`:

```text
[identify_product]
   ├── CLARIFICATION_REQUIRED / SET_BOUNDARY ──▶ END (await user input)
   ▼
[generate_lifecycle]
   ├── LIFECYCLE_REVIEW_REQUIRED ──────────────▶ END
   ▼
[collect_data]
   ├── DATA_COLLECTION ────────────────────────▶ END (collect quantities / supplier factors)
   ▼
[retrieve_factors]  (FactorMatchingEngine ──▶ AIProxyFactorResolver)
   ├── REVIEW_REQUIRED / NEEDS_FACTOR ─────────▶ END (user confirms candidate or enters factor)
   ▼
[calculate_pcf]     (CalculationEngine: unit conversion & activity CO2e math)
   ├── ERROR ──────────────────────────────────▶ END
   ▼
[generate_report]   (Stage breakdown, provenance audit, ISO 14067 eligibility) ──▶ END
```

### Frontend 4-Stage Guided UI

Implemented in `frontend/src/components/features/chat/`:
1. **Product & Boundary** (`ChatWorkspace.tsx`, `WorkflowStepper.tsx`, `ContextPanel.tsx`)
2. **Activity Data Collection** (`ActivityDataSection.tsx`)
3. **Factor Resolution & Audit** (`FactorResolutionSection.tsx`, `DataPrecedenceCards.tsx`)
4. **PCF Results & Lifecycle Breakdown** (`PcfResultsSection.tsx`)

---

## Emission Factor Datasets & Data Quality

Raw source files reside in `datasets/` and are parsed, unit-normalized, and staged into structured JSON inside `backend/staging/` (`backend/staging/staging_summary.json`):

| Dataset Key | Source File | Total Parsed | Validated | Review Required | Rejected |
| :--- | :--- | ---: | ---: | ---: | ---: |
| `UK_DEFRA` | `ghg-conversion-factors-2026-flat-format-revised.xlsx` | 7,035 | 2,216 | 4,816 | 3 |
| `ADEME_BASE_CARBONE` | `Base_Carbone_V23.6.csv` | 18,616 | 4,103 | 10,207 | 4,306 |
| `US_EPA` | `ghg-emission-factors-hub-2025.xlsx` | 212 | 211 | 0 | 1 |
| `INDIA_CEA` | `Baseline_Carbon_Dioxide_Emission_Database_Version_22.0.xlsx` | 100 | 100 | 0 | 0 |
| **Total** | — | **25,963** | **6,630** | **15,023** | **4,310** |

Ingestion parsers are located in `backend/app/services/ingestion/parsers/`:
- `defra.py` (UK DESNZ / DEFRA)
- `ademe.py` (ADEME Base Carbone)
- `epa.py` (US EPA)
- `cea.py` (India Central Electricity Authority)

---

## Project Directory Structure

```text
PCF tool/
├── README.md
├── docker-compose.production.yml
├── .env.backend.secret                 # Backend environment config (not committed)
├── datasets/                           # Source spreadsheets, CSVs, and methodology PDFs
├── docs/                               # Architecture and setup markdown guides
├── backend/
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/versions/               # Database schema migrations
│   ├── staging/                        # Normalized staged factor JSONs & summaries
│   ├── tests/                          # Pytest unit, safety, and workflow e2e tests
│   └── app/
│       ├── main.py                     # FastAPI app, CORS, health & router mounting
│       ├── core/                       # Config (Pydantic Settings) & Firebase security
│       ├── db/                         # SQLAlchemy models, DB session, CRUD helpers
│       ├── api/                        # workflow.py, conversations.py, factors.py
│       └── services/
│           ├── calculation/            # Deterministic unit conversion & CO2e engine
│           ├── ingestion/              # Parsers, units, validator, FactorMatchingEngine
│           ├── lifecycle/              # LifecyclePlanner & product/stage models
│           ├── llm/                    # GeminiAdapter with model fallback & error classes
│           ├── search/                 # TavilySearchAdapter (optional live lookup)
│           └── workflow/               # LangGraph graph, nodes, state, AIProxyFactorResolver
└── frontend/
    ├── package.json
    ├── next.config.ts                  # Standalone build & /api/* proxy rewrite
    ├── Dockerfile
    └── src/
        ├── app/                        # App Router pages (/, /login, /chat/[id])
        ├── components/                 # Layout, auth visuals, and 4-stage chat UI
        ├── lib/                        # Axios API client, Firebase setup, hooks, utils
        └── types/                      # TypeScript API interfaces
```

---

## API Reference

FastAPI serves interactive OpenAPI docs at **`http://127.0.0.1:8000/docs`**.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` & `/api/health` | Service health check |
| `GET` | `/api/ready` | Readiness check |
| `POST` | `/api/v1/workflow/start` | Initialize a conversation and classify the target product |
| `POST` | `/api/v1/workflow/clarify/{conversation_id}` | Submit clarification responses for ambiguous products |
| `POST` | `/api/v1/workflow/set_boundary/{conversation_id}` | Set functional unit & system boundary and generate lifecycle plan |
| `POST` | `/api/v1/workflow/continue/{conversation_id}` | Submit activity data/strategy, resolve factors, and calculate PCF |
| `GET` | `/api/v1/conversations/` | List conversations for the authenticated user |
| `GET` | `/api/v1/conversations/{conversation_id}` | Fetch conversation messages and persisted workflow state |
| `GET` / `POST` | `/api/v1/factors/match` | Match an activity requirement directly against staged emission factors |

---

## Database Schema

Defined in `backend/app/db/models.py` and managed with **Alembic**:

- **Users & Chat**: `users`, `conversations`, `messages`
- **Workflow & Scope**: `calculation_sessions`, `functional_units`, `system_boundaries`, `lifecycle_stages`
- **Factors & Activity Data**: `emission_factors`, `process_activities`, `emission_results`, `reports`
- **Knowledge Base**: `knowledge_documents` (with `pgvector` embeddings support)

---

## Local Setup & Running the Project

### Prerequisites

- **Python 3.10+** (tested on **Python 3.13.5**)
- **Node.js 18+** & **npm**
- **PostgreSQL** (local or **Neon PostgreSQL**)
- **Google Gemini API Key**
- **Firebase Project** (Authentication enabled)

### 1. Environment Variables

Create `.env.backend.secret` at the project root:

```env
ENV=development
DEBUG=true
DATABASE_URL=postgresql+psycopg2://<user>:<password>@<host>/<dbname>?sslmode=require
FIREBASE_PROJECT_ID=<your-firebase-project-id>
FIREBASE_SERVICE_ACCOUNT_JSON=
TESTING_AUTH_BYPASS=false
GOOGLE_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-3.1-flash-lite
TAVILY_API_KEY=
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

Create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api
NEXT_PUBLIC_FIREBASE_API_KEY=<your-firebase-web-api-key>
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=<your-project>.firebaseapp.com
NEXT_PUBLIC_FIREBASE_PROJECT_ID=<your-firebase-project-id>
NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=<your-project>.appspot.com
NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=<sender-id>
NEXT_PUBLIC_FIREBASE_APP_ID=<app-id>
```

### 2. Start the Backend (FastAPI)

```powershell
cd "backend"
.\venv\Scripts\Activate.ps1   # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend URLs:
- Health check: `http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 3. Start the Frontend (Next.js)

```powershell
cd "frontend"
npm install
npm.cmd run dev   # Linux/macOS: npm run dev
```

Frontend URL:
- Application: `http://localhost:3000`

### 4. Docker Compose (Production Template)

A production compose template (`docker-compose.production.yml`) defines `postgres` (`postgres:15-alpine`), `backend`, and `frontend` services with persistent volumes for PostgreSQL and vector storage.

---

## Testing

The backend includes unit, safety, ingestion, and end-to-end workflow test suites in `backend/tests/`:

- `test_ai_proxy_and_domain_safeguards.py` — Domain rejection (e.g., semiconductor vs. food, e-waste vs. primary manufacturing), quota handling, unit mismatch checks, and calculation eligibility
- `test_calculation.py` — Unit conversions and deterministic CO2e math
- `test_factor_matching.py` & `test_factor_matching_safety.py` — Staged dataset matching and compatibility gates
- `test_ingestion_parsers.py`, `test_data_quality.py`, & `test_staging_audit.py` — DEFRA, ADEME, EPA, and CEA ingestion validation
- `test_lifecycle_planner.py` & `test_lifecycle_planner_matrix.py` — Boundary filtering and product lifecycle plans
- `test_llm_error_handling.py` & `test_gemini.py` — Gemini adapter HTTP 401/403/429/503 and schema validation handling
- `test_workflow.py`, `test_workflow_edge_cases.py`, `test_primary_data_workflow.py`, `test_secondary_factor_resolution.py`, & `test_pcf_workflow_e2e.py` — Full LangGraph workflow execution

Run the backend tests:

```powershell
cd "backend"
.\venv\Scripts\python.exe -m pytest
```

Run frontend linting or production build checks:

```powershell
cd "frontend"
npm.cmd run lint
npm.cmd run build
```

---

## Additional Documentation

Detailed module notes are available in `docs/`:

- [`docs/01_project_overview.md`](docs/01_project_overview.md)
- [`docs/02_frontend_architecture.md`](docs/02_frontend_architecture.md)
- [`docs/03_backend_architecture.md`](docs/03_backend_architecture.md)
- [`docs/04_ai_workflow.md`](docs/04_ai_workflow.md)
- [`docs/05_setup_guide.md`](docs/05_setup_guide.md)
