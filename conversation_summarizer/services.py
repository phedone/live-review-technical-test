"""Business logic for conversation summarization.

Contains the AI summarization service and storage operations.
"""

import json
import logging
from datetime import datetime

import httpx
from redis.asyncio import Redis

from .models import (
    ConversationMessage,
    ConversationSummaryRecord,
    SummaryResult,
)

logger = logging.getLogger(__name__)


class SummarizationService:
    """Handles AI-powered conversation summarization and result storage."""

    def __init__(self, http_client: httpx.AsyncClient, redis_client: Redis, api_key: str):
        self.http_client = http_client
        self.redis_client = redis_client
        self.api_key = api_key

    async def summarize(self, messages: list[ConversationMessage]) -> SummaryResult:
        """Call OpenAI to generate a conversation summary."""
        formatted_messages = [
            {"role": msg.role.value, "content": msg.content} for msg in messages
        ]

        system_prompt = (
            "You are a contact center analyst. Summarize the following customer "
            "conversation. Provide:\n"
            "1. A concise summary (2-3 sentences)\n"
            "2. Customer sentiment (positive, negative, neutral)\n"
            "3. Key topics discussed\n"
            "4. Resolution status (resolved, unresolved, escalated)\n\n"
            "Respond in JSON format with keys: summary, sentiment, key_topics, "
            "resolution_status"
        )

        response = await self.http_client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    *formatted_messages,
                ],
                "max_tokens": 1024,
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
            },
            timeout=30.0,
        )
        response.raise_for_status()

        data = response.json()
        content = json.loads(data["choices"][0]["message"]["content"])

        return SummaryResult(
            conversation_id="",  # Set by caller
            summary=content["summary"],
            sentiment=content["sentiment"],
            key_topics=content.get("key_topics", []),
            resolution_status=content["resolution_status"],
            model_name=data["model"],
            token_usage=data.get("usage", {}),
        )

    async def store_summary(
        self,
        record: ConversationSummaryRecord,
        ttl: int = 86400 * 7,
    ) -> None:
        """Store a conversation summary in Redis."""
        key = f"summary:{record.conversation_id}"
        await self.redis_client.setex(
            key,
            ttl,
            record.model_dump_json(),
        )
        logger.info("Stored summary for conversation %s", record.conversation_id)

    async def get_summary(self, conversation_id: str) -> ConversationSummaryRecord | None:
        """Retrieve a stored conversation summary."""
        key = f"summary:{conversation_id}"
        data = await self.redis_client.get(key)
        if data is None:
            return None
        return ConversationSummaryRecord.model_validate_json(data)

    async def mark_as_processing(self, conversation_id: str) -> bool:
        """Mark a conversation as being processed.

        Returns True if successfully marked, False if already being processed.
        """
        key = f"processing:{conversation_id}"
        current = await self.redis_client.get(key)
        if current is not None:
            return False
        await self.redis_client.setex(key, 300, "processing")
        return True

    async def mark_as_completed(self, conversation_id: str) -> None:
        """Remove the processing lock after successful completion."""
        key = f"processing:lock:{conversation_id}"
        await self.redis_client.delete(key)

    async def update_conversation_status(self, conversation_id: str, status: str) -> None:
        """Update the status of a conversation in Redis."""
        key = f"conversation:status:{conversation_id}"
        await self.redis_client.set(key, status)

    async def record_usage(self, customer_id: str, tokens_used: int) -> None:
        """Record API token usage for customer billing and rate limiting."""
        month_key = datetime.utcnow().strftime("%Y-%m")
        key = f"usage:{customer_id}:{month_key}"
        await self.redis_client.incrby(key, tokens_used)
