---
name: building-adk-agents
description: Build, run, and structure agents with Google's Agent Development Kit (ADK) for Python — defining LlmAgent agents, function tools, session state, callbacks, multi-agent delegation, and workflow agents (Sequential/Loop/Parallel). Use when working with google-adk, writing agent.py / root_agent, running adk web / adk run, or when the user mentions ADK, Agent Development Kit, or Gemini agents.
---

# Building ADK agents

ADK (`google-adk`) is a Python framework for LLM-powered agents that reason, call tools, hold state, and collaborate. Every ADK app needs one `root_agent`.

## Install and project layout

```bash
pip install google-adk          # add litellm for non-Gemini models
```

ADK discovers agents by folder. The package must export `root_agent`:

```text
parent_folder/
  my_agent/
    __init__.py    # from . import agent
    agent.py       # defines root_agent
    .env           # API keys / project IDs
```

`__init__.py` must contain `from . import agent`. Run `adk` commands from `parent_folder` (the parent of the agent package), not from inside it. `adk create my_agent` scaffolds this.

## Quick start: one agent, one tool

```python
from google.adk.agents import Agent  # Agent is an alias for LlmAgent

def get_weather(city: str) -> dict:
    """Retrieves the current weather report for a specified city.

    Args:
        city: Name of the city, e.g. "New York".
    Returns:
        dict with 'status' ('success'|'error') and 'report' or 'error_message'.
    """
    if city.lower() == "new york":
        return {"status": "success", "report": "Sunny, 25C in New York."}
    return {"status": "error", "error_message": f"No weather for '{city}'."}

root_agent = Agent(
    name="weather_agent",
    model="gemini-flash-latest",
    description="Provides weather information for cities.",
    instruction="Use the get_weather tool for city weather requests. "
                "Present successful reports clearly; relay errors politely.",
    tools=[get_weather],
)
```

**Tool docstrings are not optional.** The LLM reads the docstring and type hints to decide when and how to call the tool. Write clear descriptions, document every arg, and describe the return shape. Tools should return a `dict` (use a `status` key) so the model can branch on success vs. error.

## Models and authentication

Set credentials in the agent package's `.env`. Pass the model as a string for Gemini.

Google AI Studio (simplest):
```text
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your_key   # from https://aistudio.google.com/apikey
```

Vertex AI (Google Cloud):
```text
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=your_project_id
GOOGLE_CLOUD_LOCATION=us-central1
```
Then `gcloud auth application-default login`.

Non-Gemini models go through LiteLLM: `model=LiteLlm(model="openai/gpt-4.1")` or `LiteLlm(model="claude-sonnet-4-6")`, with the matching provider key in the environment. See [reference/agents.md](reference/agents.md).

### Model roster (this project)

Model ids and thinking level are **code constants**, not env vars — they're behavior
decisions, not secrets or per-deployment values. They live in `app/core/models.py`; only
credentials and connection strings go in `.env.local`.

| Constant | Value | Use for |
|---|---|---|
| `MODEL_PRO` | `gemini-3.1-pro-preview` | Accuracy-critical reasoning and parsing (beat extraction, scene analysis). |
| `MODEL_FLASH` | `gemini-3.5-flash` | Balanced default workhorse for most agents. |
| `MODEL_FLASH_LITE` | `gemini-3.1-flash-lite` | Cheap, high-volume, or simple deterministic steps. |
| `EMBEDDING_MODEL` | `gemini-embedding-2` | Embeddings for Atlas Vector Search. |

```python
from app.core.models import MODEL_PRO, THINKING_LEVEL
```

### Gemini 3.x config rules

These apply to every Gemini 3.x agent (pro, flash, flash-lite):

- **Do not set `temperature` / `top_p` / `top_k`.** Gemini 3.x is tuned for its defaults;
  overriding them degrades reasoning. For determinism, rely on explicit instructions in the
  prompt, not a low temperature.
- **Use `thinking_level`, never the legacy `thinking_budget`** (passing both is a 400). Levels:
  `minimal` (speed), `low` (fewer steps), `medium` (default, best for most tasks), `high`
  (deepest reasoning). `minimal` is not supported on Pro. This project keeps `THINKING_LEVEL`
  in `app/core/models.py`; raise/lower per task.
- **Prompt concisely.** Reasoning models over-analyze verbose chain-of-thought prompts written
  for older models. Give direct rules; put large input data after the instructions.

```python
from google.genai import types
generate_content_config=types.GenerateContentConfig(
    thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
)
```

## Running an agent

- `adk web` — browser dev UI at `http://localhost:8000`; select the agent top-left. Dev/debug only, not production. On Windows, use `adk web --no-reload` if you hit `_make_subprocess_transport NotImplementedError`.
- `adk run my_agent` — terminal chat. Pipe a first prompt: `echo "list files" | adk run my_agent`.
- `adk api_server` — local FastAPI server for cURL testing before deploy.

Programmatic execution uses a `Runner` + a `SessionService`. The runner yields events; the final answer is the event where `event.is_final_response()` is true:

```python
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

session_service = InMemorySessionService()
await session_service.create_session(app_name="app", user_id="u1", session_id="s1")
runner = Runner(agent=root_agent, app_name="app", session_service=session_service)

content = types.Content(role="user", parts=[types.Part(text="Weather in New York?")])
async for event in runner.run_async(user_id="u1", session_id="s1", new_message=content):
    if event.is_final_response():
        print(event.content.parts[0].text)
```

In notebooks use top-level `await`; in scripts wrap in `asyncio.run(...)`.

## Going further

Read the matching reference file only when the task needs it:

- **Agent configuration** — instructions & `{state}` templating, `generate_content_config`, `input_schema`/`output_schema`, `output_key`, `include_contents`, planners, code execution, multi-model via LiteLLM, built-in tools (`google_search`), `AgentTool`: [reference/agents.md](reference/agents.md)
- **Session state & callbacks** — `ToolContext`, reading/writing `state`, `output_key` auto-save, `before_model_callback` / `before_tool_callback` guardrails: [reference/state-and-callbacks.md](reference/state-and-callbacks.md)
- **Multi-agent systems** — `sub_agents` + automatic delegation, workflow agents (`SequentialAgent`, `LoopAgent`, `ParallelAgent`), and orchestration patterns: [reference/multi-agent.md](reference/multi-agent.md)
- **No-code agents** — define agents in YAML with `adk create --type=config`: [reference/agent-config.md](reference/agent-config.md)

## Key rules

- Exactly one `root_agent` per agent package; `__init__.py` re-exports it.
- Tool docstrings + type hints drive tool selection — keep them precise.
- Tools return `dict` with a `status` key for clean error handling.
- `description` matters for delegation; `instruction` shapes behavior.
- `adk web` / `api_server` are for development, never production.
