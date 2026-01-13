"""
Utility functions for Support Automation.

Contains retry logic and other shared utilities.
"""

import functools
import logging
import random
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable:
    """
    Decorator to add retry logic with exponential backoff.

    Follows the pattern from Google ADK samples (data-science agent).

    Args:
        max_attempts: Maximum number of attempts before giving up.
        base_delay: Initial delay in seconds between retries.
        backoff_factor: Multiplier for delay after each attempt.
        exceptions: Tuple of exception types to catch and retry.

    Returns:
        Decorated function with retry logic.

    Example:
        @retry(max_attempts=3, base_delay=1.0)
        def call_api():
            return requests.get(url)
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempts = 0
            last_exception = None

            while attempts < max_attempts:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    attempts += 1
                    last_exception = e

                    if attempts >= max_attempts:
                        logger.error(
                            f"{func.__name__} failed after {max_attempts} attempts: {e}"
                        )
                        raise e

                    # Exponential backoff with jitter
                    delay = base_delay * (backoff_factor ** (attempts - 1))
                    jitter = random.uniform(0, 0.1 * delay)
                    total_delay = delay + jitter

                    logger.warning(
                        f"{func.__name__} attempt {attempts} failed: {e}. "
                        f"Retrying in {total_delay:.2f}s..."
                    )
                    time.sleep(total_delay)

            # Should not reach here, but just in case
            if last_exception:
                raise last_exception

        return wrapper

    return decorator
