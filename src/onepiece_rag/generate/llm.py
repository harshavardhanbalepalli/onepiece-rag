"""Thin Groq client (ADR 007). Model is a setting so swapping 120b <-> 20b is one env var.

Reads GROQ_API_KEY (and optional GROQ_MODEL) from .env. The SDK already retries
429/5xx with backoff (max_retries), the same idea as our wiki client.
"""

import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"


class LLM:
    def __init__(self, model: str | None = None):
        self.model = model or os.getenv("GROQ_MODEL", DEFAULT_MODEL)
        self.client = Groq(timeout=30.0, max_retries=3)

    def complete(self, system: str, user: str) -> dict:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0,              # same question -> (nearly) same answer: needed for evals
            reasoning_effort="low",     # grounded QA needs little "thinking"; keeps latency down
            include_reasoning=False,
            max_completion_tokens=1024,
        )
        usage = resp.usage
        return {
            "text": (resp.choices[0].message.content or "").strip(),
            "model": self.model,
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
        }
