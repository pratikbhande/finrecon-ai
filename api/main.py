import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes.exceptions import router as exceptions_router
from api.routes.audit import router as audit_router
from api.routes.traces import router as traces_router
from api.routes.stats import router as stats_router
from api.routes.eval import router as eval_router
from api.websocket import handle_pipeline_ws
from db.database import init_db, close_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title="FinRecon AI",
    description="Financial Reconciliation Exception Resolution API",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(exceptions_router, prefix="/api/exceptions", tags=["exceptions"])
app.include_router(audit_router, prefix="/api/audit", tags=["audit"])
app.include_router(traces_router, prefix="/api/traces", tags=["traces"])
app.include_router(stats_router, prefix="/api/stats", tags=["stats"])
app.include_router(eval_router, prefix="/api/eval", tags=["evaluation"])


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "service": "finrecon-ai", "version": "2.0.0"}


@app.get("/api/config/prompts")
async def list_prompt_versions() -> dict:
    from pathlib import Path
    from config.settings import settings
    versions = []
    system_dir = settings.prompts_dir / "system"
    for d in sorted(system_dir.iterdir()):
        if d.is_dir() and not d.name.startswith("."):
            prompts = [f.name for f in d.iterdir() if f.suffix == ".md"]
            versions.append({"version": d.name, "prompts": prompts})
    return {"versions": versions, "current": settings.prompt_version}


@app.websocket("/ws/pipeline")
async def websocket_endpoint(ws: WebSocket):
    client_id = str(uuid.uuid4())
    await handle_pipeline_ws(ws, client_id)


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
