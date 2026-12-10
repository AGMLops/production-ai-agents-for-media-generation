"""The agent helpers from lesson 2.2, adapted for dual-mode OpenRouter (dev) & Nebius Token Factory (prod).

lesson_model is the model from 2.2 with two fallbacks. token_factory_model / openrouter_model
returns one model with no fallback so 2.4 can compare judge models cleanly.
NamedCallback prints every tool call an agent makes. show_gallery shows images in the notebook.
"""

import base64
import html
import os
from pathlib import Path

from pydantic_ai.messages import FunctionToolCallEvent

# Exact course models (Nebius Token Factory IDs) and their 1:1 OpenRouter IDs
NEBIUS_TO_OPENROUTER = {
    "zai-org/GLM-5.3-Flash": "z-ai/glm-5.3-flash",
    "MiniMaxAI/MiniMax-M3.1-Flash": "minimax/minimax-m3.1-flash",
    "nvidia/Nemotron-3.5-Super-VL": "nvidia/nemotron-3.5-super-vl",
}
OPENROUTER_TO_NEBIUS = {v: k for k, v in NEBIUS_TO_OPENROUTER.items()}

MODEL_NAME = "z-ai/glm-5.3-flash"  # 1:1 OpenRouter equivalent of zai-org/GLM-5.3-Flash
FALLBACK_NAMES = ("minimax/minimax-m3.1-flash", "nvidia/nemotron-3.5-super-vl")


def _active_provider() -> str:
    """Resolve active LLM provider: 'openrouter' or 'nebius'."""
    explicit = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    if explicit in {"openrouter", "nebius"}:
        return explicit
    if os.getenv("OPENROUTER_API_KEY", "").strip():
        return "openrouter"
    if os.getenv("NEBIUS_API_KEY", "").strip():
        return "nebius"
    return "openrouter"


def resolve_model_name(model_name: str, provider: str | None = None) -> str:
    """Map between Nebius Token Factory IDs and OpenRouter IDs seamlessly."""
    target = provider or _active_provider()
    if target == "openrouter":
        return NEBIUS_TO_OPENROUTER.get(model_name, model_name)
    return OPENROUTER_TO_NEBIUS.get(model_name, model_name)


def openrouter_model(model_name: str):
    """One model on OpenRouter, with no fallback: every answer comes from this model."""
    from pydantic_ai.models.openrouter import OpenRouterModel
    from pydantic_ai.providers.openrouter import OpenRouterProvider

    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Add it to hw2/.env (or set LLM_PROVIDER=nebius with NEBIUS_API_KEY)."
        )
    resolved = resolve_model_name(model_name, provider="openrouter")
    return OpenRouterModel(
        model_name=resolved,
        provider=OpenRouterProvider(api_key=api_key),
    )


def nebius_token_factory_model(model_name: str):
    """One model on Nebius Token Factory, with no fallback."""
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider

    api_key = os.getenv("NEBIUS_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("NEBIUS_API_KEY is not set. Add it to hw2/.env.")
    resolved = resolve_model_name(model_name, provider="nebius")
    return OpenAIChatModel(
        model_name=resolved,
        provider=OpenAIProvider(
            base_url="https://api.tokenfactory.nebius.com/v1/",
            api_key=api_key,
        ),
    )


def token_factory_model(model_name: str):
    """Compatibility wrapper used by 2.4 notebooks: routes to OpenRouter or Nebius Token Factory."""
    if _active_provider() == "openrouter":
        return openrouter_model(model_name)
    return nebius_token_factory_model(model_name)


def lesson_model():
    """The model from 2.2 with two fallbacks, routed to OpenRouter (dev) or Nebius (prod)."""
    from pydantic_ai.models.fallback import FallbackModel

    return FallbackModel(*(token_factory_model(name) for name in (MODEL_NAME, *FALLBACK_NAMES)))


def show_gallery(items: list[tuple[str | Path, str]], width: int = 240):
    """Show images side by side, each with a caption under it: [(path, caption), ...]."""
    from IPython.display import HTML

    cells = []
    for path, caption in items:
        path = Path(path)
        mime = "image/webp" if path.suffix == ".webp" else "image/png"
        data = base64.b64encode(path.read_bytes()).decode()
        cells.append(
            f'<figure style="margin:4px;width:{width}px">'
            f'<img src="data:{mime};base64,{data}" style="width:100%">'
            f'<figcaption style="font-size:12px;white-space:pre-line">{html.escape(caption)}</figcaption></figure>'
        )
    return HTML(f'<div style="display:flex;flex-wrap:wrap">{"".join(cells)}</div>')


class NamedCallback:
    def __init__(self, agent):
        self.agent_name = agent.name
        self.calls: list[tuple[str, object]] = []

    async def print_function_calls(self, ctx, event):
        if hasattr(event, "__aiter__"):
            async for sub in event:
                await self.print_function_calls(ctx, sub)
            return

        if isinstance(event, FunctionToolCallEvent):
            tool_name = event.part.tool_name
            args = event.part.args
            self.calls.append((tool_name, args))
            print(f"TOOL CALL ({self.agent_name}): {tool_name}({args})")

    async def __call__(self, ctx, event):
        return await self.print_function_calls(ctx, event)
