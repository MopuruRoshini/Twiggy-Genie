# Twiggy Genie — AI-Powered Food Ordering Ecosystem

**India's First AI Food Ordering Assistant**, built for the **AI Engineer Competition 2026**.

Twiggy Genie is a full-stack, zero-mock food ordering platform connecting a responsive React frontend, a FastAPI commerce backend, an authenticated Streamable HTTP MCP server (`/mcp`), and a Gemini-powered multi-turn ordering agent (`google-genai`) — all backed by the official **120-restaurant, 3,000-dish** dataset persisted in SQLAlchemy/PostgreSQL.

---

## Key Features (M1–M6)

- **M1 — Authentication & User Profiles**: Sign up, login, logout, bcrypt password hashing, JWT authentication, forgot-password with hashed 6-digit OTP email verification (Resend / SMTP), profile editing, saved delivery addresses (with coordinates for ETA), dietary profiles (`veg`, `jain`, `eggetarian`, `nonveg`), canonicalized allergen lists, default budgets, and strict per-user data isolation.
- **M2 — Commerce REST API**: Real search, filtering (city, cuisine, diet, price, rating, ETA, open status), categorized menus, documented Haversine + road-factor delivery ETA model, cross-city & maximum delivery-radius validation (`MAX_DELIVERY_DISTANCE_KM=30`, returning `422 OUT_OF_DELIVERY_ZONE`), persistent cart, single-use confirmation IDs with server-persisted user approval timestamps, closed-restaurant blocking, and persistent order lifecycle (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` + `CANCELLED`).
- **M3 — Remote MCP Server (`/mcp`)**: Official MCP Python SDK v2 (`MCPServer`) with Streamable HTTP transport, per-user Bearer token authentication, and all **8 typed tools** (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **M4 — Genie AI Agent**: Real Google Gemini API (`google-genai`) multi-turn tool calling executing the exact same MCP tool registry with SSE streaming, Markdown-formatted responses & bill tables (`react-markdown` + `remark-gfm`), shared RPM rate limiting (`gemini_rate_limit.py`), collapsible live tool traces, clarifying questions, cart modifications, and mandatory `preview_order` → explicit confirmation flow.
- **M5 — Backend-Enforced Safety Guardrails**: Deterministic Python enforcement of diet restrictions, allergen blocking (including conservative blocking of missing/null allergen records), high-value (`> ₹2,000`) secondary confirmation, replay/expiry/cross-user confirmation protection, atomic order placement, and prompt-injection neutralization for untrusted catalogue text.
- **M6 — Reproducible Evaluations**: Evaluation harness (`backend/evals/run_evals.py`) covering the 40 official intents from `dataset/twiggy_genie_v1/intents.json`.
- **15 Complete React Pages**: Homepage (matching the reference layout with Forest Green `#064B3D`, Dark Green `#073D32`, Fresh Green `#15966B`, Warm Cream `#FFF9F0`, and Orange `#FF922E`), Restaurant Discovery, Restaurant Details, Food Categories, Dish Details, 3-Column Genie AI Workspace, Shopping Cart, Checkout, Order Tracking, My Orders, Login, Sign Up, Profile & Addresses, Dietary Preferences, and About / MCP Docs.

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, React Router, `react-markdown` + `remark-gfm`
- **Backend**: Python 3.10+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, bcrypt, python-jose
- **Database**: PostgreSQL 16 (production / Docker Compose; SQLite supported via `DATABASE_URL` for local quick start)
- **MCP Server**: Official `mcp` Python SDK v2 (`MCPServer`, Streamable HTTP transport)
- **AI Agent**: Official `google-genai` SDK (`gemini-3.5-flash-lite` configurable via `GEMINI_MODEL`)
- **Testing**: pytest, FastAPI TestClient, live Streamable HTTP MCP JSON-RPC tests

---

## Project Structure

```text
TWIGGY-GENIE/
├── frontend/                  # React + Vite + TypeScript + Tailwind UI (15 pages)
│   ├── public/images/         # Editorial food photography assets
│   ├── src/
│   │   ├── components/        # Navbar, BrandLogo, RestaurantCard, DishCard, Footer
│   │   ├── context/           # Auth, Cart, Theme, Toast providers
│   │   ├── pages/             # All 15 complete application pages
│   │   ├── services/api.ts    # Typed REST + SSE client
│   │   └── types/             # TypeScript domain models
│   └── vercel.json            # SPA rewrite config
├── backend/
│   ├── alembic/               # Database migrations
│   ├── app/
│   │   ├── api/               # auth, eval_token, restaurants, cart, orders, agent
│   │   ├── database/          # session.py & idempotent ingest.py
│   │   ├── models/            # 15 SQLAlchemy ORM entities
│   │   ├── schemas/           # Pydantic request/response contracts
│   │   ├── security/          # JWT/bcrypt auth & M5 guardrails
│   │   ├── services/          # eta.py, commerce.py, order_lifecycle.py, agent.py
│   │   ├── config.py
│   │   └── main.py            # FastAPI app mounting REST + /mcp
│   ├── mcp_server/
│   │   ├── server.py          # Official MCP v2 server + Bearer auth middleware
│   │   └── tools/             # 8 required typed MCP tools
│   ├── evals/
│   │   ├── run_evals.py       # M6 reproducible evaluation script
│   │   └── results/           # Two verified final M6 JSON reports
│   ├── tests/                 # 44 automated pytest tests
│   ├── Dockerfile
│   └── requirements.txt
├── dataset/twiggy_genie_v1/   # Official dataset (120 restaurants, 3,000 dishes, 40 intents)
├── docker-compose.yml         # PostgreSQL 16 + FastAPI backend
├── render.yaml                # Render Blueprint deployment config
├── ARCHITECTURE.md
└── .env.example
```

---

## Local Setup & Quick Start

### 1. Environment Variables

Copy `.env.example` to `backend/.env` (or project root `.env`) and fill in your real keys:

```bash
cp .env.example backend/.env
```

Key variables:
- `DATABASE_URL`: PostgreSQL URL (`postgresql+psycopg://twiggy:twiggy_dev_password@localhost:5432/twiggy_genie`) or SQLite URL (`sqlite:///./twiggy_genie.db`)
- `JWT_SECRET_KEY`: Strong random secret string
- `GEMINI_API_KEY`: Your real Google Gemini API key (required for live Genie AI responses; the app returns a clear `503 GEMINI_API_KEY_MISSING` error instead of faking AI replies when unset)
- `GEMINI_MODEL`: Gemini model name (default `gemini-3.5-flash-lite`)
- `GEMINI_RPM_LIMIT`: Client-side request-rate cap below provider tier limits (default `12`)
- `MAX_DELIVERY_DISTANCE_KM`: Maximum allowed road delivery radius in km within the restaurant's city (default `30`)
- `CORS_ORIGINS` / `PUBLIC_API_URL` / `APP_URL`: Allowed frontend origin(s), backend public URL, and frontend URL for email links
- `EMAIL_FROM` + `RESEND_API_KEY` (or `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`): Transactional email provider required for Forgot Password OTP delivery (returns `503` honestly if unconfigured)
- `VITE_API_URL` (in `frontend/.env`): Deployed backend base URL for production frontend builds

### 2. Start PostgreSQL (Optional with Docker)

```bash
docker compose up -d postgres
```

### 3. Backend Setup, Migration & Idempotent Dataset Ingestion

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.database.ingest
uvicorn app.main:app --reload --port 8000
```

Running `python -m app.database.ingest` multiple times is fully idempotent and preserves exact official IDs (`R001`–`R120`, `D0001`–`D3000`).

Standalone MCP server (optional, separate port `8001` — already mounted inside FastAPI at `/mcp`):

```bash
python -m mcp_server.server
```

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api`, `/mcp`, and `/health` to `http://localhost:8000`.

---

## Evaluation Token API (`POST /api/eval/token`)

Create a fresh isolated user with a custom dietary/allergen/city/budget profile and receive a Bearer token valid for `/mcp` and all REST endpoints:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response:

```json
{
  "token": "<jwt-bearer-token>"
}
```

Supported `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.

---

## External MCP Client Setup

- **Endpoint**: `http://localhost:8000/mcp` (or `https://<deployed-api>/mcp`)
- **Transport**: Streamable HTTP
- **Auth Header**: `Authorization: Bearer <token-from-eval-or-login>`

### Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector http://localhost:8000/mcp
```

Add header `Authorization: Bearer <token>` in the Inspector UI, connect, and invoke any of the 8 tools:
- `search_restaurants`
- `get_menu` (e.g. `{"restaurant_id": "R001"}`)
- `add_to_cart` (e.g. `{"dish_id": "D0001", "quantity": 1}`)
- `view_cart`
- `preview_order`
- `place_order` (e.g. `{"confirmation_id": "CFM-...", "high_value_confirm": false}`)
- `track_order`
- `cancel_order`

### Direct JSON-RPC Example

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Authorization: Bearer <token>" \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

---

## Testing & M6 Evaluations

### Automated Test Suite

```bash
cd backend
pytest -v
```

Latest verified run: **44 passed, 0 failed** (covers exact `/api/eval/token` contract, signup/login/profile/address isolation, forgot-password OTP & session invalidation, dataset integrity, closed-restaurant blocking, cross-city & `> 30 km` delivery-zone rejection (`422 OUT_OF_DELIVERY_ZONE`), persistent user/high-value (`> ₹2,000`) order approval gates, single-use/expired/modified/replayed/cross-user confirmations, order lifecycle state machine, strict Jain & ₹500 total-budget guardrails Tests A–J, Gemini rate-limiter retry behavior, dietary/allergen/null-allergen guardrails, prompt-injection sanitization, zero-mock `GEMINI_API_KEY` error handling, and live Streamable HTTP `/mcp` protocol tests).

### M6 Evaluation Runner (`backend/evals/run_evals.py`)

```bash
# Deterministic backend + MCP verification across all 40 official intents
python evals/run_evals.py --mode mcp_backend --limit 40

# Live end-to-end Gemini Agent + MCP eval (requires GEMINI_API_KEY in backend/.env)
python evals/run_evals.py --mode agent --limit 30
```

#### Actual Verified Results — Deterministic Backend & MCP Guardrail Suite (`--mode mcp_backend`, 40 intents)

- **Report**: `backend/evals/results/eval_mcp_backend_20261227_082841.json`
- **Timestamp**: `2026-12-27T08:28:41.968828+00:00`
- **Total tasks**: `40`
- **Passed tasks**: `40`
- **Task success rate**: `100.0%` (`1.0`)
- **Constraint violations**: `0`
- **Average tool calls**: `2.92`
- **Average latency**: `379.8 ms`
- **Total cost**: `$0.0` (deterministic DB + MCP verification; live LLM metrics are reported separately below)

#### Actual Verified Results — Live Gemini Agent + MCP M6 Benchmark (`--mode agent --limit 30`)

- **Report**: `backend/evals/results/eval_agent_20261227_084934.json`
- **Model**: `gemini-3.5-flash-lite` (throttled cleanly at `12 RPM` safety margin below Free Tier 15 RPM via `app/services/gemini_rate_limit.py`)
- **Database**: Isolated temporary SQLite (`AUTO_PROGRESS_ORDERS=false`, removed after run; live PostgreSQL untouched)
- **Timestamp**: `2026-12-27T08:49:34Z`
- **Total / Completed / Passed**: `30` / `30` / `30`
- **Task success rate**: `100.0%` (`1.0`)
- **Rate-limited / Infra failures / Incomplete**: `0` / `0` / `0`
- **Constraint violations**: `0`
- **Orders placed**: `0`
- **HTTP 429 retries**: `0` (prevented by shared request-level limiter; `331.35 s` total pacing wait)
- **Average tool calls**: `3.53`
- **Average latency**: `22,028.5 ms` (includes client-side Free Tier RPM pacing waits)
- **Estimated API cost**: `$0.101842` (from actual Gemini token usage metadata at `$0.15`/1M input, `$0.60`/1M output)

#### Actual Verified Results — Strict Jain & ₹500 Total Budget Regression Suite (`2026-12-27`)

- **Backend & MCP regression suite (`pytest -v`)**: Includes Tests A–J in `backend/tests/test_jain_budget_guardrails.py` covering strict DB Jain verification (`veg_type='veg' AND jain_friendly=true`), excluding `jain_friendly=False` and missing `None` flags, rejecting ₹450 dishes & multi-dish combos whose fees/taxes exceed ₹500, empty budget results, read-only recommendation guarantee (cart untouched), explicit error handling when final Gemini synthesis fails, single vs. two ₹286 dish combinations, and card sanitization.
- **Live Gemini (`gemini-3.5-flash-lite`) verification**: `"I have a strict total budget of ₹500, including delivery charges, platform fees and taxes. Recommend Jain-friendly dishes only..."` executed `validate_order_budget`, `search_restaurants`, and `get_menu` (read-only, `cart_modified=False`), returning verified dishes from **Chaat House 49** (`Jeera Rice` `D1201` ₹184 + `Paneer Butter Masala (Combo)` `D1214` ₹184; Subtotal ₹368 + Delivery ₹89 + Platform ₹5 + GST ₹18 = **₹480**, Remaining **₹20**).

---

## Deployment

- **Backend + PostgreSQL**: Deploy using `render.yaml` (Render Blueprint) or `docker compose up --build`. Run `alembic upgrade head && python -m app.database.ingest` on startup (configured in `backend/Dockerfile`).
- **Frontend**: Deploy `frontend/` to Vercel (`vercel.json` handles SPA rewrites) with `VITE_API_URL` pointing to your deployed backend URL.
- **CORS**: Set `CORS_ORIGINS` on the backend to your deployed Vercel origin.

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed system design, DB relationships, confirmation-ID security, ETA math, and guardrail internals.
