"""灵枢 - 路由保护中间件（纯 ASGI，不缓冲流式响应）"""
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .services.auth_service import decode_token, user_store

PUBLIC_PATHS = {
    "/login", "/register", "/health", "/docs", "/redoc", "/openapi.json",
}


def _is_public(path: str) -> bool:
    return (
        path.startswith("/static/")
        or path.startswith("/api/v1/auth/")
        or path in PUBLIC_PATHS
    )


class AuthMiddleware:
    """纯 ASGI 中间件，避免 BaseHTTPMiddleware 破坏 StreamingResponse"""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if _is_public(path) or not path.startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        auth = headers.get(b"authorization", b"").decode("latin-1")
        if not auth.startswith("Bearer "):
            response = JSONResponse({"detail": "未登录"}, status_code=401)
            await response(scope, receive, send)
            return

        payload = decode_token(auth[7:])
        if not payload:
            response = JSONResponse({"detail": "登录已过期"}, status_code=401)
            await response(scope, receive, send)
            return

        user = user_store.get_by_id(int(payload["sub"]))
        if not user:
            response = JSONResponse({"detail": "用户不存在"}, status_code=401)
            await response(scope, receive, send)
            return

        scope.setdefault("state", {})["user"] = user
        await self.app(scope, receive, send)
