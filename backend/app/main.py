import contextlib
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import agent, auth, cart, eval_token, orders, restaurants
from app.config import get_settings
from app.database.ingest import ingest_dataset
from app.database.session import Base, SessionLocal, engine
from app.models.entities import Restaurant
from mcp_server.server import build_mcp_asgi_app, mcp_server

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
mcp_asgi_app = build_mcp_asgi_app(streamable_http_path="/")


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure tables exist & auto-ingest official dataset ONLY if restaurants table is empty
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        count = db.query(Restaurant).count()
        if count == 0:
            try:
                rc, dc = ingest_dataset(db)
                logger.info("Auto-ingested official dataset: %d restaurants, %d dishes", rc, dc)
            except FileNotFoundError as exc:
                logger.error("Dataset missing on startup: %s", exc)
    async with mcp_server.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API & MCP Server",
    version="1.0.0",
    description=(
        "Complete AI-powered food ordering backend with REST Commerce APIs, "
        "exact /api/eval/token endpoint, Genie Gemini AI agent, and authenticated Streamable HTTP /mcp server."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


# Avoid 307 trailing-slash redirects on POST /mcp by normalizing exact /mcp path before router dispatch
@app.middleware("http")
async def normalize_mcp_path(request, call_next):
    if request.scope.get("path") == "/mcp":
        request.scope["path"] = "/mcp/"
        request.scope["raw_path"] = b"/mcp/"
    return await call_next(request)


@app.get("/")
def root():
    return {
        "service": "Twiggy Genie API",
        "version": "1.0.0",
        "docs": "/docs",
        "mcp_endpoint": "/mcp",
        "eval_token_endpoint": "/api/eval/token",
        "health": "/health",
    }


@app.get("/health")
def health():
    from sqlalchemy import text

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            rest_count = db.query(Restaurant).count()
        return {
            "status": "healthy",
            "database": "connected",
            "restaurants": rest_count,
            "gemini_configured": bool(settings.gemini_api_key),
            "mcp_endpoint": "/mcp",
        }
    except Exception as exc:
        return JSONResponse(status_code=503, content={"status": "unhealthy", "error": str(exc)})


# Register REST routers
app.include_router(eval_token.router)
app.include_router(auth.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(agent.router)

# Mount authenticated remote MCP Streamable HTTP server at /mcp
app.mount("/mcp", mcp_asgi_app)
