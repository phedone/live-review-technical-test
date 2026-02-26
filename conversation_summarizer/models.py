"""Domain models for the conversation summarization pipeline."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ConversationStatus(str, Enum):
    """Status of a conversation in the summarization pipeline."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"


class MessageRole(str, Enum):
    """Role of a participant in a conversation message."""

    CUSTOMER = "customer"
    AGENT = "agent"
    SYSTEM = "system"


class ConversationMessage(BaseModel):
    """A single message within a conversation."""

    role: MessageRole
    content: str
    timestamp: datetime


class ConversationEndedEvent(BaseModel):
    """Event published when a customer conversation ends."""

    conversation_id: str
    customer_id: str
    queue_name: str
    messages: list[ConversationMessage]
    ended_at: datetime


class SummaryResult(BaseModel):
    """Result of an AI summarization.

    Contains the generated summary along with metadata about the
    summarization process for auditing and cost tracking.
    """

    conversation_id: str
    summary: str
    sentiment: str = Field(description="Overall customer sentiment: positive, negative, neutral")
    key_topics: list[str] = Field(default_factory=list)
    resolution_status: str = Field(description="Whether the issue was resolved: resolved, unresolved, escalated")
    model_name: str = Field(description="AI model used for summarization")
    token_usage: dict = Field(
        default_factory=dict,
        description="Token usage breakdown: prompt_tokens, completion_tokens, total_tokens",
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SummaryCompletedEvent(BaseModel):
    """Event published when a summary has been successfully generated.

    Downstream consumers use this to trigger notifications, update CRM, etc.
    """

    conversation_id: str
    customer_id: str
    summary: str
    sentiment: str
    resolution_status: str
    completed_at: datetime = Field(default_factory=datetime.utcnow)


class ConversationSummaryRecord(BaseModel):
    """Stored record of a conversation summary in Redis."""

    conversation_id: str
    customer_id: str
    summary: str
    sentiment: str
    key_topics: list[str]
    resolution_status: str
    model_name: str
    token_usage: dict
    created_at: datetime
    queue_name: Optional[str] = None
