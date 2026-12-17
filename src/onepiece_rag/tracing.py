"""Langfuse tracing setup (ADR 008). Import `langfuse` from here, never call get_client() elsewhere.

Order matters: .env must be loaded BEFORE the client is created, otherwise it starts without keys
and silently disables itself. With no keys at all, tracing is a no-op and the app still works.

Env vars (in .env): LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL,
optional LANGFUSE_TRACING_ENVIRONMENT (defaults to "development" here).
"""

import os

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("LANGFUSE_TRACING_ENVIRONMENT", "development")
os.environ.setdefault("LANGFUSE_TIMEOUT", "20")  # seconds per export; the 5 s default dropped 1 batch on our Wi-Fi

from langfuse import get_client, propagate_attributes  # noqa: E402  (must come after load_dotenv)

langfuse = get_client()

__all__ = ["langfuse", "propagate_attributes"]
