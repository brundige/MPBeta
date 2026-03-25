"""Rate-limited HTTP client for scraping Mountain Project."""

import asyncio
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_semaphore = asyncio.Semaphore(settings.max_concurrent_requests)
_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "MountainProjectDBBuilder/1.0 (Python/FastAPI)"
            },
        )
    return _client


async def fetch_page(url: str, max_retries: int = 3) -> str | None:
    """Fetch a page with rate limiting and exponential backoff."""
    client = get_client()
    for attempt in range(max_retries):
        async with _semaphore:
            try:
                await asyncio.sleep(settings.scrape_delay_seconds)
                response = await client.get(url)
                if response.status_code == 429:
                    wait = 2 ** (attempt + 1)
                    logger.warning(f"Rate limited on {url}, waiting {wait}s")
                    await asyncio.sleep(wait)
                    continue
                response.raise_for_status()
                return response.text
            except httpx.HTTPStatusError as e:
                logger.error(f"HTTP {e.response.status_code} for {url}")
                if attempt == max_retries - 1:
                    return None
            except httpx.RequestError as e:
                logger.error(f"Request error for {url}: {e}")
                if attempt == max_retries - 1:
                    return None
                await asyncio.sleep(2 ** attempt)
    return None


async def close_client():
    global _client
    if _client and not _client.is_closed:
        await _client.aclose()
        _client = None
