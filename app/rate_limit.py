"""灵枢 - 简易内存限流"""
import time
from collections import defaultdict
from threading import Lock

from fastapi import HTTPException, Request

from .config import AI_RATE_LIMIT, AI_RATE_WINDOW


class RateLimiter:
    def __init__(self, max_requests: int = 30, window_sec: int = 60):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def check(self, key: str):
        now = time.time()
        with self._lock:
            hits = [t for t in self._hits[key] if now - t < self.window_sec]
            if len(hits) >= self.max_requests:
                raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
            hits.append(now)
            self._hits[key] = hits


ai_rate_limiter = RateLimiter(max_requests=AI_RATE_LIMIT, window_sec=AI_RATE_WINDOW)


async def rate_limit_ai(request: Request):
    user = getattr(request.state, "user", None)
    key = f"user:{user['id']}" if user else f"ip:{request.client.host if request.client else 'unknown'}"
    ai_rate_limiter.check(key)
