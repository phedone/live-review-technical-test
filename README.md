# Conversation Summarizer

An async conversation summarization service built with [FastStream](https://faststream.airt.ai/) and Redis Streams for a CCaaS (Contact Center as a Service) platform.

## Overview

When a customer conversation ends, the system processes it through an AI-powered summarization pipeline:

1. An external system publishes a `ConversationEndedEvent` to the `conversation.ended` Redis stream
2. The summarizer service consumes the event, sends the conversation to OpenAI for analysis, and stores the result
3. A `SummaryCompletedEvent` is published to the `summary.completed` stream for downstream consumers (CRM updates, notifications, etc.)

## Architecture

```
[External System] → "conversation.ended" stream
        ↓
  handle_conversation_ended  (consumer group: summarizer-group)
    1. Mark conversation as processing
    2. Validate messages exist
    3. Call AI summarization (OpenAI)
    4. Store summary in Redis
    5. Mark as completed
        ↓
  "summary.completed" stream
        ↓
  handle_summary_completed  (consumer group: notification-group)
    → Trigger downstream notifications
```

## Project Structure

```
conversation_summarizer/
    models.py       — Pydantic domain models and event schemas
    config.py       — Application settings via pydantic-settings
    services.py     — Business logic (AI summarization + storage)
    handlers.py     — FastStream message handlers
    app.py          — Application factory and lifespan management
    tests/
        test_handlers.py — Unit tests
```

## Setup

```bash
# Install dependencies
uv sync --group dev

# Configure environment
export SUMMARIZER_REDIS_URL=redis://localhost:6379
export SUMMARIZER_OPENAI_API_KEY=sk-...

# Run tests
uv run python -m pytest conversation_summarizer/tests/ -v

# Start the service
uv run faststream run conversation_summarizer.app:create_app --factory
```

## Configuration

The service is configured via environment variables with the `SUMMARIZER_` prefix. See `config.py` for all available settings.

| Variable | Default | Description |
|----------|---------|-------------|
| `SUMMARIZER_REDIS_URL` | `redis://localhost:6379` | Redis connection URL |
| `SUMMARIZER_OPENAI_API_KEY` | — | OpenAI API key |
| `SUMMARIZER_OPENAI_MODEL` | `gpt-4o-mini` | Model for summarization |
| `SUMMARIZER_MAX_RETRIES` | `3` | Max retry attempts |
| `SUMMARIZER_SUMMARY_TTL_SECONDS` | `2592000` | Summary storage TTL (30 days) |
