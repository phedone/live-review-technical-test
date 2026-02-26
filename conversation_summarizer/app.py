"""Application setup and lifespan management.

Configures the FastStream application with Redis broker and
initializes service dependencies.
"""

import logging

import httpx
from faststream import FastStream
from faststream.redis import RedisBroker
from redis.asyncio import Redis

from .config import get_settings
from .handlers import router
from .services import SummarizationService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> FastStream:
    """Create and configure the FastStream application."""
    settings = get_settings()

    broker = RedisBroker(url=settings.redis_url)
    broker.include_router(router)

    app = FastStream(broker)

    # Shared state for cleanup on shutdown
    _state: dict = {}

    @app.on_startup
    async def on_startup() -> None:
        """Initialize service dependencies."""
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        http_client = httpx.AsyncClient()

        service = SummarizationService(
            http_client=http_client,
            redis_client=redis_client,
            api_key=settings.openai_api_key,
        )

        _state["redis_client"] = redis_client
        _state["http_client"] = http_client

        # Make service available to handlers via FastStream dependency injection
        app.context.set_global("service", service)

        logger.info("Summarization service initialized")

    @app.after_shutdown
    async def on_shutdown() -> None:
        """Clean up resources."""
        await _state["http_client"].aclose()
        await _state["redis_client"].aclose()
        logger.info("Summarization service shut down")

    return app
