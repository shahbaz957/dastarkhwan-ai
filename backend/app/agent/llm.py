import os

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv

load_dotenv()

def get_llm(
    model: str | None = None,
    model_provider: str | None = None,
    temperature: float = 0.0,
):
    model_provider = model_provider or os.getenv("LLM_PROVIDER", "groq")
    model = model or os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

    key_names = {
        "groq": "GROQ_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
    }
    key_name = key_names.get(model_provider)
    if not key_name:
        raise ValueError(f"Unsupported model provider: {model_provider}")

    api_key = os.getenv(key_name)
    if not api_key:
        raise RuntimeError(f"{key_name} is not set")

    options = {
        "model": model,
        "model_provider": model_provider,
        "api_key": api_key,
    }
    if temperature != 0.0:
        options["temperature"] = temperature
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