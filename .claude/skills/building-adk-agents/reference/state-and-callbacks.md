# Session state and callbacks

Memory across turns, plus hooks to inspect/modify/block model and tool calls.

- [Session state basics](#session-state-basics)
- [Reading/writing state from tools (ToolContext)](#tool-state)
- [Auto-saving responses (output_key)](#output_key)
- [before_model_callback (input guardrail)](#before_model_callback)
- [before_tool_callback (argument guardrail)](#before_tool_callback)

## Session state basics

`session.state` is a dict scoped to (`app_name`, `user_id`, `session_id`) that persists across turns. Initialize it at creation:

```python
session = await session_service.create_session(
    app_name="app", user_id="u1", session_id="s1",
    state={"user_preference_temperature_unit": "Celsius"},
)
```

`InMemorySessionService` is non-persistent (testing only). `get_session()` returns a copy — mutating that copy does not change stored state. In production, state changes flow through tools/callbacks returning `state_delta`, not direct manipulation.

## Tool state

Add a trailing `tool_context: ToolContext` parameter; ADK injects it. Read with `.get(key, default)`, write by assignment.

```python
from google.adk.tools.tool_context import ToolContext

def get_weather_stateful(city: str, tool_context: ToolContext) -> dict:
    unit = tool_context.state.get("user_preference_temperature_unit", "Celsius")
    # ... compute report in the preferred unit ...
    tool_context.state["last_city_checked"] = city   # write back to state
    return {"status": "success", "report": "..."}
```

## output_key

Set `output_key="some_key"` on an agent to auto-save its final response text to `state["some_key"]` each turn. This is the standard way to pass results between agents in a pipeline. The last responding agent wins for a given key in a turn.

```python
Agent(name="weather_agent_v4", model="gemini-flash-latest",
      instruction="...", tools=[get_weather_stateful],
      output_key="last_weather_report")
```

## before_model_callback

Runs just before the request goes to the LLM. Return `None` to proceed, or an `LlmResponse` to block the call and return that response instead.

```python
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from typing import Optional

def block_keyword_guardrail(callback_context: CallbackContext,
                            llm_request: LlmRequest) -> Optional[LlmResponse]:
    last_user_text = ""
    for content in reversed(llm_request.contents):
        if content.role == "user" and content.parts and content.parts[0].text:
            last_user_text = content.parts[0].text
            break
    if "BLOCK" in last_user_text.upper():
        callback_context.state["guardrail_block_keyword_triggered"] = True
        return LlmResponse(content=types.Content(role="model",
            parts=[types.Part(text="Request blocked: contains 'BLOCK'.")]))
    return None  # allow

Agent(..., before_model_callback=block_keyword_guardrail)
```

Common uses: input validation/filtering, policy guardrails, injecting timely context. The callback on a parent agent does NOT automatically apply to sub-agents.

## before_tool_callback

Runs after the LLM picks a tool and args, before the tool executes. Return `None` to proceed (optionally after mutating `args` in place), or a `dict` to skip the tool and use that dict as the tool result.

```python
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from typing import Optional, Dict, Any

def block_paris_tool_guardrail(tool: BaseTool, args: Dict[str, Any],
                               tool_context: ToolContext) -> Optional[Dict]:
    if tool.name == "get_weather_stateful" and args.get("city", "").lower() == "paris":
        tool_context.state["guardrail_tool_block_triggered"] = True
        return {"status": "error",
                "error_message": "Policy: weather checks for Paris are disabled."}
    return None  # allow

Agent(..., before_tool_callback=block_paris_tool_guardrail)
```

Common uses: argument validation, resource protection, dynamic argument rewriting. Both callbacks can be set on the same agent.

Other hooks (not shown): `after_model_callback`, `after_tool_callback`, `before_agent_callback`, `after_agent_callback`.
