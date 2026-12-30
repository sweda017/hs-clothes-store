"""Thin wrapper around the Gemini API with the tool / function-calling loop.

Flow:  user text -> Gemini -> (function call -> Django runs it on the database -> result
back to Gemini)* -> final friendly reply.  Gemini never touches the database directly.
"""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)
_client = None


def is_configured():
    return bool(settings.GEMINI_API_KEY)


def get_client():
    global _client
    if _client is None:
        from google import genai
        from google.genai import types

        _client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=settings.GEMINI_TIMEOUT_SECONDS * 1000),
        )
    return _client


def build_declarations(tool_decls):
    from google.genai import types

    return [types.FunctionDeclaration(**d) for d in tool_decls]


def history_to_contents(history):
    """[(role, text)] with role 'user'|'model' -> Gemini Content list (alternating roles)."""
    from google.genai import types

    contents = []
    for role, text in history:
        if not text:
            continue
        if contents and contents[-1].role == role:
            contents[-1].parts.append(types.Part(text=text))
        else:
            contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
    while contents and contents[0].role != "user":  # must start with a user turn
        contents.pop(0)
    return contents


def run_chat(system_prompt, history, user_msg, tool_decls, tool_impls, client=None):
    """Return (reply_text, cards, tools_used). Raises on API failure (caller falls back)."""
    from google.genai import types

    client = client or get_client()
    cfg = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=[types.Tool(function_declarations=build_declarations(tool_decls))],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    contents = history_to_contents(history)
    if contents and contents[-1].role == "user":  # merge so roles keep alternating
        contents[-1].parts.append(types.Part(text=user_msg))
    else:
        contents.append(types.Content(role="user", parts=[types.Part(text=user_msg)]))

    cards, tools_used = [], []
    for _ in range(settings.GEMINI_MAX_TOOL_ROUNDS):
        resp = client.models.generate_content(model=settings.GEMINI_MODEL, contents=contents, config=cfg)
        calls = resp.function_calls
        if not calls:
            return (resp.text or "").strip(), cards, tools_used

        # keep the model's turn exactly as returned (it carries thought signatures)
        contents.append(resp.candidates[0].content)
        response_parts = []
        for call in calls:
            tools_used.append(call.name)
            impl = tool_impls.get(call.name)
            try:
                result = impl(**(call.args or {})) if impl else {"ok": False, "error": "Unknown tool."}
            except TypeError:
                result = {"ok": False, "error": "Invalid arguments for this tool."}
            except Exception:  # never leak internals to the model or the customer
                logger.exception("Tool %s failed", call.name)
                result = {"ok": False, "error": "Something went wrong running that action."}
            cards.extend(result.pop("_cards", []))
            response_parts.append(types.Part.from_function_response(name=call.name, response={"result": result}))
        contents.append(types.Content(role="user", parts=response_parts))

    return "", cards, tools_used  # too many rounds -> caller shows hand-off message
