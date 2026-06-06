"""灵枢智能客服平台 - V1 基础API层 + 认证 + AI"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import CORS_ORIGINS
from .database import db
from .routers import tickets, categories, responses, knowledge, chat, agent, auth
from .middleware import AuthMiddleware
from .services.llm import close_client
from .services.auth_service import user_store
from .services.rag import kb

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    db.flush()
    user_store.flush()
    kb.flush()
    await close_client()


app = FastAPI(
    title="灵枢智能客服平台",
    description="从基础 CRUD 到 AI Agent 的进阶项目 — V1 基础 API 层 + 认证",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuthMiddleware)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(auth.router, prefix="/api/v1")
app.include_router(tickets.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(responses.router, prefix="/api/v1")
app.include_router(knowledge.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(agent.router, prefix="/api/v1")

_PAGES = {
    "/": "admin.html",
    "/chat": "chat.html",
    "/agent": "agent.html",
    "/admin": "admin.html",
    "/login": "login.html",
    "/register": "register.html",
}


def _page_handler(filename: str):
    def handler():
        return FileResponse(STATIC_DIR / filename)
    return handler


for _route, _filename in _PAGES.items():
    app.add_api_route(_route, _page_handler(_filename), methods=["GET"])


@app.get("/health")
def health():
    return {"status": "ok"}
