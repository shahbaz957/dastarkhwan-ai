import os
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

def get_llm(model: str = "claude-sonnet-5-5", model_provider: str = "anthropic", temperature: float = 0.0):
    """
    Initializes and returns a chat model using LangChain's init_chat_model.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY") if model_provider == "anthropic" else os.getenv("OPENAI_API_KEY")
    options = {"model": model, "model_provider": model_provider, "api_key": api_key}
    if temperature != 0.0:
        options["temperature"] = temperature
    return init_chat_model(**options)

def invoke_llm_safely(messages: list, system_prompt: str = None, model: str = "claude-sonnet-5-5", model_provider: str = "anthropic") -> str:
    """
    Invokes the LLM safely using init_chat_model with error handling and fallback handoff message on failure.
    """
    try:
        llm = get_llm(model=model, model_provider=model_provider)
        formatted_messages = []
        if system_prompt:
            formatted_messages.append(SystemMessage(content=system_prompt))
        for m in messages:
            if isinstance(m, str):
                formatted_messages.append(HumanMessage(content=m))
            else:
                formatted_messages.append(m)

        response = llm.invoke(formatted_messages)
        return response.content
    except Exception as e:
        print(f"LLM invocation error: {e}")
        return "Maazrat, thori technical rukawat hai. Main aapko hamare staff se connect kar raha hoon taake aapki behtar madad ho sake."
