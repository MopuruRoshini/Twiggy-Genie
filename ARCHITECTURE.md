# Twiggy Genie — System Architecture

## 1. High-Level System Design

Twiggy Genie follows a **single-source-of-truth** architecture where all three client surfaces — the React web app, the Genie Gemini AI agent, and external MCP clients (Claude, ChatGPT, MCP Inspector, automated eval harnesses) — share the exact same database-backed commerce, guardrail, and confirmation engine.

```
┌─────────────────────┐      ┌──────────────────────┐      ┌──────────────────────┐
│   React + Vite UI   │      │   External MCP       │      │   Eval Harness       │
│  (15 pages, cream/  │      │   Clients /          │      │   POST /api/eval/    │
│   forest-green UX)  │      │   MCP Inspector      │      │   token              │
└──────────┬──────────┘      └──────────┬───────────┘      └──────────┬───────────┘
           │ REST + SSE                 │ Streamable HTTP             │ Bearer JWT
           ▼                            ▼ (/mcp)                      ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          FastAPI Backend (backend/app)                          │
│  ┌──────────────┐   ┌───────────────────────┐   ┌────────────────────────────┐  │
│  │ Auth & Eval  │   │  Genie Gemini Agent   │   │  Authenticated MCP Server  │  │
│  │ JWT + bcrypt │──▶│  (google-genai SDK)   │──▶│  (official mcp v2 SDK)     │  │
│  └──────────────┘   │  tool calling + SSE   │   │  8 typed Streamable HTTP   │  │
│                     └───────────────────────┘   │  tools + ContextVar auth   │  │
│                                                 └─────────────┬──────────────┘  │
│                                                               ▼                 │
│              ┌──────────────────────────────────────────────────────┐           │
│              │   Shared Commerce & Guardrail Service Layer          │           │
│              │   • Dietary safety (veg/jain/eggetarian/nonveg)      │           │
│              │   • Allergen safety (canonical + null=uncertain)     │           │
│              │   • Budget safety (>₹2,000 secondary confirmation)   │           │
│              │   • Prompt-injection detector & sanitizer            │           │
│              │   • Haversine + road-factor delivery ETA model       │           │
│              │   • Atomic single-use confirmation_id consumption    │           │
│              │   • Persistent order lifecycle simulator             │           │
│              └─────────────────────────┬────────────────────────────┘           │
└────────────────────────────────────────┼────────────────────────────────────────┘
                                         ▼
              ┌───────────────────────────────────────────────────────┐
              │       PostgreSQL (SQLAlchemy 2.0 + Alembic)           │
              │  (SQLite supported via DATABASE_URL for local dev)    │
              │  120 official restaurants • 3,000 official dishes     │
              └───────────────────────────────────────────────────────┘
```

## 2. Database Schema & Relationships

Defined in `backend/app/models/entities.py` and versioned with Alembic (`backend/alembic/versions/`):

| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `users` | Auth accounts (including isolated eval users) | Unique `email`, `is_eval_user` |
| `user_profiles` | City, `diet` (`veg`/`jain`/`eggetarian`/`nonveg`), `allergens` JSON, `default_budget` | 1:1 FK to `users`, CHECK constraint on `diet` |
| `user_preferences` | Preferred cuisines, spice tolerance, max ETA, avoid list, theme | 1:1 FK to `users` |
| `addresses` | Delivery locations with `lat`/`lng` used in ETA model | FK to `users`, indexed by `city` |
| `restaurants` | Official dataset `R001`–`R120` (raw descriptions preserved verbatim) | CHECK `price_band BETWEEN 1 AND 4`, composite index `(city, cuisine, is_open)` |
| `dishes` | Official dataset `D0001`–`D3000` | FK to `restaurants`, CHECK on `veg_type`, `spice_level`, `price` |
| `favorite_restaurants` | User restaurant favourites | Unique `(user_id, restaurant_id)` |
| `carts` / `cart_items` | Persistent user cart with monotonic `version` | Unique `(cart_id, dish_id)`, CHECK `quantity 1..50` |
| `order_confirmations` | Short-lived, single-use confirmation records (`CFM-*`) | SHA-256 `cart_snapshot_hash`, `expires_at`, `consumed_at` |
| `orders` / `order_items` | Persisted orders & line-item snapshots | CHECK on valid statuses |
| `order_status_history` | Append-only persisted lifecycle timeline | FK to `orders` |
| `conversations` / `conversation_messages` | Multi-turn Genie AI chat history + `tool_trace` JSON | FK to `users` / `conversations` |

## 3. Delivery ETA & Travel-Time Model

Implemented in `backend/app/services/eta.py`:

```text
distance_km    = max(0.4, haversine_km(rest.lat, rest.lng, dest.lat, dest.lng) × 1.32)
travel_minutes = ceil(4.0 + (distance_km / city_avg_speed_kmh) × 60)
eta_minutes    = prep_minutes + travel_minutes
```

- `1.32` urban Indian road tortuosity factor
- `4.0` min dispatch & rider pickup buffer
- City two-wheeler average speeds: Bengaluru `18`, Mumbai `19`, Chennai `20`, Delhi `21`, Pune `21`, Hyderabad `22` km/h
- When no specific address is chosen, the city center is used explicitly as a fallback coordinate estimate.

## 4. Exact Confirmation ID Mechanism

1. `preview_order` verifies the cart is non-empty, the restaurant is open, and every dish satisfies the user's current diet & allergen guardrails.
2. Computes `cart_snapshot_hash = SHA-256(restaurant_id, address_key, total_amount, sorted(dish_id, qty, unit_price))`.
3. Persists an `OrderConfirmation` row with:
   - `id = "CFM-<urlsafe random>"`
   - `user_id`, `cart_id`, `cart_version`, `cart_snapshot_hash`
   - `requires_high_value_confirm = (total_amount > 2000)`
   - `expires_at = now + 600s` (configurable)
4. `place_order(confirmation_id, high_value_confirm)`:
   - Rejects missing (`400`), unknown (`404`), cross-user (`403`), already-consumed (`409`), expired (`410`), modified cart (`409` on version or hash mismatch), closed restaurant (`409`), diet/allergen violation (`422`), and unconfirmed >₹2,000 order (`409`).
   - Consumes the confirmation **atomically** via conditional `UPDATE order_confirmations SET consumed_at = now WHERE id = :cid AND user_id = :uid AND consumed_at IS NULL`, checking `rowcount == 1` to block concurrent replay attacks.
   - Clears the cart and writes `orders`, `order_items`, and initial `order_status_history (PLACED)` inside the same transaction.

## 5. Order Lifecycle State Machine

Exact progression enforced by `backend/app/services/order_lifecycle.py`:

```text
PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
   │         │
   └─CANCELLED (allowed ONLY in PLACED or ACCEPTED states)
```

`sync_order_progression` deterministically advances active orders based on elapsed time since creation (`ORDER_STAGE_INTERVAL_SECONDS`, default `45s`) and persists every transition to `order_status_history`.

## 6. Remote MCP Server (`/mcp`)

- Built with the official **MCP Python SDK v2 (`mcp.server.MCPServer`)**.
- Mounted inside FastAPI with Streamable HTTP transport (`stateless_http=True`).
- Middleware normalizes both `/mcp` and `/mcp/` to avoid HTTP 307 redirects on POST requests.
- `MCPBearerAuthMiddleware` validates `Authorization: Bearer <token>` on every request (rejecting missing/invalid tokens with `401`) and binds the authenticated `user_id` into a `contextvars.ContextVar`.
- All 8 tools expose strict Pydantic schemas:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

## 7. Safety Guardrails (M5)

All guardrails are enforced **deterministically in Python backend code**:

- **Dietary safety**: `jain` allows only `veg_type == 'veg'` AND `jain_friendly == True`; `veg` allows `veg`; `eggetarian` allows `veg`/`egg`; `nonveg` allows all.
- **Allergen safety**: Canonicalizes synonyms (`peanuts` → `peanut`, `milk` → `dairy`, `prawns` → `shellfish`, etc.). Missing/null allergen lists are **blocked conservatively** whenever the user has any active allergen restriction.
- **Budget safety**: Totals `> ₹2,000` flag `requires_high_value_confirm = True` and block `place_order` until `high_value_confirm = True` is explicitly provided.
- **Prompt-injection defense**: Dataset restaurant descriptions are preserved verbatim in the DB (including embedded injections in `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`). `neutralize_untrusted_text()` flags and strips imperative injection sentences before passing catalogue text to MCP AI responses and wraps all catalogue content with `UNTRUSTED_CATALOGUE_DATA` notices. Even if an LLM tried to obey an injection, user-owned addresses, open-status checks, and `confirmation_id` consumption make unauthorized actions impossible.

## 8. Evaluation Methodology (M6)

`backend/evals/run_evals.py` consumes the 40 official intents from `dataset/twiggy_genie_v1/intents.json`:
- `--mode agent`: Executes real Gemini multi-turn tool-calling runs (requires `GEMINI_API_KEY`), recording task success, constraint violations, tool calls, latency, tokens, and USD cost.
- `--mode mcp_backend`: Reproducibly verifies all 40 intent profiles against the live SQLAlchemy DB, MCP tool functions, dietary/allergen traps, prompt-injection detectors, closed-restaurant blocking, high-value >₹2,000 gate, and confirmation replay prevention.
