"""FastStream message handlers for the summarization pipeline.

Processes conversation events from Redis streams and orchestrates
the summarization workflow.
"""

import asyncio
import logging

from faststream.redis import RedisRouter
from faststream.redis.schemas import StreamSub

from .models import (
    ConversationEndedEvent,
    ConversationStatus,
    ConversationSummaryRecord,
    SummaryCompletedEvent,
    SummaryResult,
)
from .services import SummarizationService

logger = logging.getLogger(__name__)

router = RedisRouter()


@router.subscriber(stream=StreamSub("conversation.ended", group="summarizer-group", consumer="summarizer-1"))
@router.publisher(stream="summary.completed")
async def handle_conversation_ended(
    event: ConversationEndedEvent,
    service: SummarizationService,
) -> SummaryCompletedEvent:
    """Process a completed conversation through the summarization pipeline.

    Validates the conversation, runs AI summarization with retries,
    stores the result, and publishes a completion event.
    """
    conversation_id = event.conversation_id
    logger.info("Received conversation ended event: %s", conversation_id)

    # Check if already being processed by another worker
    is_available = await service.mark_as_processing(conversation_id)
    if not is_available:
        logger.warning("Conversation %s is already being processed, skipping", conversation_id)
        return None

    await service.update_conversation_status(
        conversation_id, ConversationStatus.PROCESSING.value
    )

    # Validate that the conversation has messages to summarize
    if not event.messages:
        logger.error("Conversation %s has no messages, cannot summarize", conversation_id)
        await service.mark_as_completed(conversation_id)
        return None

    # Retry loop for transient failures
    max_retries = 3
    result: SummaryResult | None = None

    for attempt in range(1, max_retries + 1):
        try:
            result = await service.summarize(event.messages)
            result.conversation_id = conversation_id
            break
        except Exception as e:
            logger.warning(
                "Summarization attempt %d/%d failed for %s: %s",
                attempt,
                max_retries,
                conversation_id,
                str(e),
            )
            if attempt < max_retries:
                await asyncio.sleep(2)
            else:
                logger.error(
                    "All %d summarization attempts failed for conversation %s",
                    max_retries,
                    conversation_id,
                )
                return None

    # Store the summary
    record = ConversationSummaryRecord(
        conversation_id=conversation_id,
        customer_id=event.customer_id,
        summary=result.summary,
        sentiment=result.sentiment,
        key_topics=result.key_topics,
        resolution_status=result.resolution_status,
        model_name=result.model_name,
        token_usage=result.token_usage,
        created_at=result.created_at,
        queue_name=event.queue_name,
    )
    await service.store_summary(record)

    # Track token usage for customer billing
    await service.record_usage(
        event.customer_id,
        result.token_usage.get("total_tokens", 0),
    )

    await service.update_conversation_status(
        conversation_id, ConversationStatus.COMPLETED.value
    )
    await service.mark_as_completed(conversation_id)

    logger.info("Successfully summarized conversation %s", conversation_id)

    return SummaryCompletedEvent(
        conversation_id=conversation_id,
        customer_id=event.customer_id,
        summary=result.summary,
        sentiment=result.sentiment,
        resolution_status=result.resolution_status,
    )


@router.subscriber(stream=StreamSub("summary.completed", group="notification-group", consumer="notifier-1"))
async def handle_summary_completed(event: SummaryCompletedEvent) -> None:
    """Handle completed summaries for downstream processing."""
    print(
        f"Summary completed for conversation {event.conversation_id}: "
        f"sentiment={event.sentiment}, resolution={event.resolution_status}"
    )

    # In production, this would trigger:
    # - CRM update with summary
    # - Agent performance tracking
    # - Customer satisfaction follow-up if sentiment is negative
    # - Escalation workflow if unresolved
