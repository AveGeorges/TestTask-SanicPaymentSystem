import time
from collections import defaultdict, deque
from functools import wraps
from threading import Lock
from typing import Callable, Deque, Dict

from sanic import Request, exceptions


class SlidingWindowLimiter:
    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def hit(self, key: str) -> bool:
        """True если запрос разрешён, False если лимит исчерпан."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.ip or "unknown"


def rate_limit(limiter: SlidingWindowLimiter) -> Callable:
    def decorator(handler: Callable) -> Callable:
        @wraps(handler)
        async def wrapper(request: Request, *args, **kwargs):
            key = f"{handler.__name__}:{_client_key(request)}"
            if not limiter.hit(key):
                raise exceptions.SanicException(
                    "Too many requests", status_code=429
                )
            return await handler(request, *args, **kwargs)

        return wrapper

    return decorator
