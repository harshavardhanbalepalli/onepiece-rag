"""Thin Groq client (ADR 007). Model is a setting so swapping 120b <-> 20b is one env var.

Reads GROQ_API_KEY (and optional GROQ_MODEL) from .env. The SDK already retries
429/5xx with backoff (max_retries), the same idea as our wiki client.

Tracing (ADR 008): every call is recorded as a Langfuse `generation`, the one observation
type that carries model name, token usage and cost.
"""

import os

from groq import Groq

from onepiece_rag.tracing import langfuse

DEFAULT_MODEL = "openai/gpt-oss-120b"


class LLM:
    def __init__(self, model: str | None = None):
        self.model = model or os.getenv("GROQ_MODEL", DEFAULT_MODEL)
        self.client = Groq(timeout=30.0, max_retries=3)

    def complete(self, system: str, user: str, name: str = "generate-answer") -> dict:
        params = {
            "temperature": 0,               # same question -> (nearly) same answer: needed for evals
            "reasoning_effort": "low",      # grounded QA needs little "thinking"; keeps latency down
            "max_completion_tokens": 1024,
        }
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        with langfuse.start_as_current_observation(
            as_type="generation", name=name, model=self.model,
            input=messages, model_parameters=params,
        ) as gen:
            resp = self.client.chat.completions.create(
                model=self.model, messages=messages, include_reasoning=True, **params,
            )
            msg = resp.choices[0].message
            text = (msg.content or "").strip()
            usage = resp.usage
            gen.update(
                output=text,
                usage_details={"input": usage.prompt_tokens, "output": usage.completion_tokens}
                if usage else None,
                # the model's hidden "thinking": kept in the trace for debugging, never shown to users
                metadata={"reasoning": getattr(msg, "reasoning", None)},
            )
        return {
            "text": text,
            "model": self.model,
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
        }
