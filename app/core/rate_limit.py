import math
import time
from collections.abc import Awaitable, Callable

from fastapi import HTTPException, Request, status
from limits import parse
from limits.aio.strategies import MovingWindowRateLimiter
from limits.storage import storage_from_string

from app.core.config import get_settings

_limiter = MovingWindowRateLimiter(
    storage_from_string(get_settings().rate_limit_storage_uri)
)


def rate_limit(limit: str) -> Callable[[Request], Awaitable[None]]:
    item = parse(limit)

    async def check_rate_limit(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        identifiers = (request.url.path, client_ip)

        if await _limiter.hit(item, *identifiers):
            return

        window = await _limiter.get_window_stats(item, *identifiers)
        retry_after = max(1, math.ceil(window.reset_time - time.time()))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests",
            headers={
                "Retry-After": str(retry_after),
            },
        )

    return check_rate_limit
