import time
import logging
from typing import Callable, Any, TypeVar
import asyncio
from app.config import settings
from app.utils.errors import BudgetExceededError

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryableError(Exception):
    """Exception that should trigger a retry."""
    pass


def retry_with_backoff(
    max_retries: int = None,
    delay_ms: int = None,
    backoff_factor: float = None,
    retryable_errors: tuple = (RetryableError, Exception),
):
    """
    Decorator for automatic retry with exponential backoff.
    
    Args:
        max_retries: Maximum number of retries
        delay_ms: Initial delay in milliseconds
        backoff_factor: Multiplier for delay after each retry
        retryable_errors: Tuple of exceptions to retry on
    """
    max_retries = max_retries or settings.MAX_RETRIES
    delay_ms = delay_ms or settings.RETRY_DELAY_MS
    backoff_factor = backoff_factor or settings.RETRY_BACKOFF_FACTOR

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, **kwargs) -> T:
            last_exception = None
            current_delay = delay_ms

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except BudgetExceededError:
                    # Retrying a budget block would only burn more money
                    raise
                except retryable_errors as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {str(e)}. "
                            f"Retrying in {current_delay}ms..."
                        )
                        time.sleep(current_delay / 1000)
                        current_delay = int(current_delay * backoff_factor)
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}: {str(e)}"
                        )

            raise last_exception

        return wrapper

    return decorator


async def async_retry_with_backoff(
    max_retries: int = None,
    delay_ms: int = None,
    backoff_factor: float = None,
    retryable_errors: tuple = (RetryableError, Exception),
):
    """
    Decorator for automatic retry with exponential backoff (async version).
    """
    max_retries = max_retries or settings.MAX_RETRIES
    delay_ms = delay_ms or settings.RETRY_DELAY_MS
    backoff_factor = backoff_factor or settings.RETRY_BACKOFF_FACTOR

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        async def wrapper(*args, **kwargs) -> Any:
            last_exception = None
            current_delay = delay_ms

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except BudgetExceededError:
                    raise
                except retryable_errors as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {str(e)}. "
                            f"Retrying in {current_delay}ms..."
                        )
                        await asyncio.sleep(current_delay / 1000)
                        current_delay = int(current_delay * backoff_factor)

            raise last_exception

        return wrapper

    return decorator
