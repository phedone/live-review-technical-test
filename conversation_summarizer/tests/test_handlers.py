"""Tests for conversation summarization handlers."""

import logging
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from conversation_summarizer.handlers import (
    handle_conversation_ended,
    handle_summary_completed,
)
from conversation_summarizer.models import (
    ConversationEndedEvent,
    ConversationMessage,
    MessageRole,
    SummaryCompletedEvent,
    SummaryResult,
)


@pytest.fixture
def sample_messages():
    return [
        ConversationMessage(
            role=MessageRole.CUSTOMER,
            content="Hi, I need help with my billing issue",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
        ),
        ConversationMessage(
            role=MessageRole.AGENT,
            content="I'd be happy to help. Can you provide your account number?",
            timestamp=datetime(2024, 1, 15, 10, 31, 0),
        ),
        ConversationMessage(
            role=MessageRole.CUSTOMER,
            content="Sure, it's ACC-12345. I was charged twice last month.",
            timestamp=datetime(2024, 1, 15, 10, 32, 0),
        ),
        ConversationMessage(
            role=MessageRole.AGENT,
            content="I can see the duplicate charge. I've issued a refund that will appear in 3-5 business days.",
            timestamp=datetime(2024, 1, 15, 10, 35, 0),
        ),
        ConversationMessage(
            role=MessageRole.CUSTOMER,
            content="Great, thank you for resolving this quickly!",
            timestamp=datetime(2024, 1, 15, 10, 36, 0),
        ),
    ]


@pytest.fixture
def sample_event(sample_messages):
    return ConversationEndedEvent(
        conversation_id="conv-abc-123",
        customer_id="cust-456",
        queue_name="billing-support",
        messages=sample_messages,
        ended_at=datetime(2024, 1, 15, 10, 40, 0),
    )


@pytest.fixture
def mock_summary_result():
    return SummaryResult(
        conversation_id="conv-abc-123",
        summary="Customer reported a duplicate billing charge. Agent verified and issued a refund.",
        sentiment="positive",
        key_topics=["billing", "duplicate charge", "refund"],
        resolution_status="resolved",
        model_name="gpt-4o-mini",
        token_usage={"prompt_tokens": 150, "completion_tokens": 80, "total_tokens": 230},
    )


@pytest.fixture
def mock_service(mock_summary_result):
    """Create a fully mocked service for handler testing."""
    service = AsyncMock()
    service.mark_as_processing.return_value = True
    service.summarize.return_value = mock_summary_result
    service.store_summary.return_value = None
    service.mark_as_completed.return_value = None
    service.update_conversation_status.return_value = None
    return service


@pytest.mark.asyncio
async def test_handle_conversation_ended_success(sample_event, mock_service, mock_summary_result):
    """Test successful conversation summarization."""
    result = await handle_conversation_ended(sample_event, mock_service)

    mock_service.mark_as_processing.assert_called_once_with("conv-abc-123")
    mock_service.summarize.assert_called_once_with(sample_event.messages)
    mock_service.store_summary.assert_called_once()
    mock_service.mark_as_completed.assert_called_once_with("conv-abc-123")

    assert result is not None
    assert result.conversation_id == "conv-abc-123"


@pytest.mark.asyncio
async def test_handle_conversation_ended_already_processing(sample_event, mock_service):
    """Test skipping a conversation that's already being processed."""
    mock_service.mark_as_processing.return_value = False

    result = await handle_conversation_ended(sample_event, mock_service)

    assert result is None
    mock_service.summarize.assert_not_called()


@pytest.mark.asyncio
async def test_handle_conversation_ended_empty_messages(mock_service):
    """Test handling of conversation with no messages."""
    event = ConversationEndedEvent(
        conversation_id="conv-empty-789",
        customer_id="cust-000",
        queue_name="general",
        messages=[],
        ended_at=datetime(2024, 1, 15, 12, 0, 0),
    )

    result = await handle_conversation_ended(event, mock_service)

    assert result is None
    mock_service.summarize.assert_not_called()


@pytest.mark.asyncio
async def test_handle_conversation_ended_retries_on_failure(sample_event, mock_service):
    """Test that summarization is retried on failure."""
    mock_service.summarize.side_effect = [
        Exception("API timeout"),
        SummaryResult(
            conversation_id="conv-abc-123",
            summary="Retry succeeded summary",
            sentiment="neutral",
            key_topics=["billing"],
            resolution_status="resolved",
            model_name="gpt-4o-mini",
            token_usage={},
        ),
    ]

    with patch("conversation_summarizer.handlers.asyncio.sleep", new_callable=AsyncMock):
        result = await handle_conversation_ended(sample_event, mock_service)

    assert result is not None
    assert mock_service.summarize.call_count == 2


@pytest.mark.asyncio
async def test_handle_conversation_ended_logs_on_failure(sample_event, mock_service, caplog):
    """Test logging when all retries are exhausted."""
    mock_service.summarize.side_effect = Exception("Persistent API error")

    with patch("conversation_summarizer.handlers.asyncio.sleep", new_callable=AsyncMock):
        with caplog.at_level(logging.ERROR):
            result = await handle_conversation_ended(sample_event, mock_service)

    assert result is None
    assert "All 3 summarization attempts failed for conversation conv-abc-123" in caplog.text
