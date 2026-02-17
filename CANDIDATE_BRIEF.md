# Code Review Exercise — Candidate Brief

## Scenario

You are reviewing a pull request from a junior engineer on your team. The code implements an async conversation summarization service for a CCaaS (Contact Center as a Service) platform using FastStream and Redis Streams.

The service is functional and tests pass, but it has not yet been reviewed. Your task is to perform a thorough code review.

## Evaluation Criteria

- **Design & Architecture** — Quality of the overall design and engineering decisions
- **Correctness** — Whether the code behaves correctly in all scenarios
- **Test Quality** — Whether the tests are effective and well-designed
- **Communication** — Clarity, prioritization, and actionability of your feedback

## Instructions

1. Take 60-90 minutes to review the codebase
2. Walk us through your findings as you go — think out loud
3. Prioritize what you'd flag as blocking vs. non-blocking in a real PR review
4. Suggest specific improvements where possible

## Prerequisites

If you want to run the code locally, you will need:
- **Python 3.11+** — [python.org](https://www.python.org/downloads/)
- **uv** — [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/)
- **Redis** (only if you want to run the service itself) — e.g. `brew install redis` or `docker run -p 6379:6379 redis`

Running the code is optional — you can review it entirely by reading. The tests run without Redis.

## Getting Started

```bash
uv sync --group dev
uv run python -m pytest conversation_summarizer/tests/ -v
```

Start wherever feels natural — most reviewers begin with the models or the main handler.
