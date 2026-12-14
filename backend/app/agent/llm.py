import os

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv

load_dotenv(
    os.path.join(os.path.dirname(__file__), "..", "..", ".env"),
    override=True,
)

_PROVIDERS = {
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


def _api_key_for_provider(provider: str) -> str:
    key_name = _PROVIDERS.get(provider)
    if not key_name:
        raise ValueError(
            f"Unsupported LLM_PROVIDER={provider!r}. Use one of: {', '.join(_PROVIDERS)}"
        )
    special = {
        # OmniRoute / OpenAI-compatible gateways often use one key env name
        "openai": os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY"),
        "groq": os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY"),
    }
    api_key = special.get(provider) or os.getenv(key_name)
    if not api_key:
        raise RuntimeError(
            f"{key_name} (or LLM_API_KEY) is not set for LLM_PROVIDER={provider}"
        )
    return api_key


def resolve_llm_config() -> dict[str, str | None]:
    """Effective LLM routing from .env (for /health and debugging)."""
    provider = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()
    model = os.getenv("LLM_MODEL") or os.getenv("OMNIROUTE_MODEL") or "openai/gpt-oss-120b"
    if provider == "groq":
        base_url = os.getenv("GROQ_BASE_URL")
    else:
        base_url = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    key_var = _PROVIDERS.get(provider, "GROQ_API_KEY")
    has_key = bool(
        os.getenv("GROQ_API_KEY") if provider == "groq" else os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY")
    )
    return {
        "llm_provider": provider,
        "llm_model": model,
        "llm_base_url": base_url,
        "llm_key_env": key_var if has_key else f"{key_var} (missing)",
    }


def get_llm(
    model: str | None = None,
    model_provider: str | None = None,
    temperature: float = 0.0,
):
    """
    Chat model for the ordering agent. Defaults: Groq direct (LLM_PROVIDER=groq).

    OmniRoute (any provider or combo you configured in the OmniRoute dashboard):
      LLM_PROVIDER=openai
      OPENAI_API_KEY=<OmniRoute API key from Dashboard → API Keys>
      LLM_BASE_URL=http://localhost:20128/v1
      LLM_MODEL=auto                    # router picks an eligible route
      LLM_MODEL=<your-combo-id>         # or a named combo from OmniRoute
      LLM_MODEL=provider/model-id       # or e.g. gemini/gemini-2.5-flash

    Provider keys (Groq, Gemini, etc.) stay inside OmniRoute only — not in this app's .env.
    """
    model_provider = model_provider or os.getenv("LLM_PROVIDER", "groq")
    model = model or os.getenv("LLM_MODEL") or os.getenv("OMNIROUTE_MODEL") or "openai/gpt-oss-120b"

    options: dict = {
        "model": model,
        "model_provider": model_provider,
        "api_key": _api_key_for_provider(model_provider),
    }
    if temperature != 0.0:
        options["temperature"] = temperature

    # Groq must hit api.groq.com unless GROQ_BASE_URL is set — ignore OmniRoute URLs.
    if model_provider == "groq":
        base_url = os.getenv("GROQ_BASE_URL")
    else:
        base_url = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    if base_url:
        options["base_url"] = base_url.rstrip("/")

    return init_chat_model(**options)


def invoke_llm_safely(
    messages: list,
    system_prompt: str | None = None,
    model: str | None = None,
    model_provider: str | None = None,
) -> str:
    try:
        llm = get_llm(model=model, model_provider=model_provider)
        formatted_messages = []
        if system_prompt:
            formatted_messages.append(SystemMessage(content=system_prompt))
        for message in messages:
            formatted_messages.append(
                HumanMessage(content=message) if isinstance(message, str) else message
            )

        response = llm.invoke(formatted_messages)
        return response.content
    except Exception as exc:
        print(f"LLM invocation error: {exc}")
        return (
            "Maazrat, thori technical rukawat hai. "
            "Main aapko hamare staff se connect kar raha hoon."
        )