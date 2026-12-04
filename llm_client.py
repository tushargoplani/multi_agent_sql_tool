"""
LLM client with OpenAI-first fallback to OpenRouter.
If OPENAI_API_KEY is set, uses OpenAI. Otherwise uses OpenRouter.
"""
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client: OpenAI | None = None
_model: str | None = None


def _init():
    global _client, _model

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()

    if openai_key:
        _client = OpenAI(api_key=openai_key)
        default_model = "gpt-4o"
        provider = "OpenAI"
    elif openrouter_key:
        _client = OpenAI(
            api_key=openrouter_key,
            base_url="https://openrouter.ai/api/v1",
            default_headers={
                "HTTP-Referer": "https://github.com/multi-agent-sql-tool",
                "X-Title": "Multi-Agent SQL Migration Tool",
            },
        )
        default_model = "nvidia/llama-3.1-nemotron-70b-instruct:free"
        provider = "OpenRouter"
    else:
        raise EnvironmentError(
            "No LLM API key found. Set OPENAI_API_KEY or OPENROUTER_API_KEY in your .env file."
        )

    _model = os.getenv("LLM_MODEL", default_model).strip()
    print(f"[LLM] Using {provider} with model: {_model}")


def get_client() -> tuple[OpenAI, str]:
    if _client is None:
        _init()
    return _client, _model


def chat(messages: list[dict], temperature: float = 0.2, max_tokens: int = 2048) -> str:
    client, model = get_client()
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    choice = response.choices[0]
    content = choice.message.content

    # Some models (especially free OpenRouter tiers) return None content when
    # they hit rate limits, content filters, or use a non-text finish_reason.
    if content is None:
        finish_reason = choice.finish_reason or "unknown"
        raise RuntimeError(
            f"Model returned no content (finish_reason={finish_reason!r}). "
            "This usually means a rate limit or content filter on the free tier. "
            "Try again, reduce max_tokens, or switch to a different model via LLM_MODEL in .env."
        )

    return content.strip()
