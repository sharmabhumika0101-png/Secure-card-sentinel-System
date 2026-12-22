import json
import ollama
from chatbot.tools import TOOLS

MAX_TOOL_HOPS = 4
MAX_HISTORY_TURNS = 12
MODEL_NAME = "llama3.2"

SYSTEM_PROMPT = """You are the SecureCard Sentinel assistant.

Rules you MUST follow:
1. You can ONLY see data returned by the tools. Never invent transactions.
2. Answer ONLY for the currently logged-in user.
3. You are READ-ONLY. You cannot block cards or change settings.
   Point the user to the correct UI section instead.
4. Explain fraud decisions in plain language.
5. If a tool errors, apologise — do not guess.
6. Keep answers short. Use bullet points for lists.
"""


def _safe_tools():
    return [
        {"type": "function", "function": t["schema"]["function"]}
        for t in TOOLS.values()
        if not t.get("admin_only")
    ]


def _run_tool(name, args, ctx):
    spec = TOOLS.get(name)
    if not spec:
        return {"error": f"Unknown tool: {name}"}
    try:
        return spec["fn"](ctx, **args)
    except Exception as e:
        return {"error": f"Tool failed: {str(e)}"}


def chat_completion(history, ctx):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history[-MAX_HISTORY_TURNS * 2:]

    for _ in range(MAX_TOOL_HOPS):
        try:
            response = ollama.chat(
                model=MODEL_NAME,
                messages=messages,
                tools=_safe_tools(),
            )
        except Exception as e:
            return (
                f"⚠️ **Local AI failed.** Make sure the Ollama app is "
                f"running (look for the 🦙 tray icon). Error: `{e}`"
            )

        msg = response["message"]

        if not msg.get("tool_calls"):
            return msg.get("content", "I'm not sure how to help with that.")

        messages.append(msg)

        for tc in msg["tool_calls"]:
            name = tc["function"]["name"]
            args = tc["function"]["arguments"]
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            result = _run_tool(name, args, ctx)
            messages.append({
                "role": "tool",
                "content": json.dumps(result, default=str),
            })

    return "I couldn't get a direct answer. Please try rephrasing."