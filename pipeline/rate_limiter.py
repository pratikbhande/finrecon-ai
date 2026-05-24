import asyncio
import functools
import logging
from typing import TypeVar, Callable, Any

import anthropic

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])

_semaphore: asyncio.Semaphore | None = None


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        from config.settings import settings
        _semaphore = asyncio.Semaphore(settings.concurrency_limit)
    return _semaphore


def with_retry(max_retries: int = 3, base_delay: float = 1.0) -> Callable[[F], F]:
    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            sem = _get_semaphore()
            async with sem:
                last_exc: Exception | None = None
                for attempt in range(max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except anthropic.RateLimitError as e:
                        last_exc = e
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "Rate limited (attempt %d/%d) — retrying in %.1fs",
                            attempt + 1, max_retries + 1, delay,
                        )
                        await asyncio.sleep(delay)
                    except anthropic.APIConnectionError as e:
                        last_exc = e
                        delay = base_delay * (2 ** attempt)
                        logger.warning(
                            "Connection error (attempt %d/%d) — retrying in %.1fs",
                            attempt + 1, max_retries + 1, delay,
                        )
                        await asyncio.sleep(delay)
                    except anthropic.APIStatusError as e:
                        if e.status_code in (500, 529):
                            last_exc = e
                            delay = base_delay * (2 ** attempt)
                            logger.warning(
                                "Server error %d (attempt %d/%d) — retrying in %.1fs",
                                e.status_code, attempt + 1, max_retries + 1, delay,
                            )
                            await asyncio.sleep(delay)
                        else:
                            raise
                raise last_exc  # type: ignore[misc]
        return wrapper  # type: ignore[return-value]
    return decorator
