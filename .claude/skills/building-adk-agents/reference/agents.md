# LlmAgent configuration

Reference for configuring a single `LlmAgent` (aliased `Agent`).

- [Identity](#identity)
- [Instructions and state templating](#instructions-and-state-templating)
- [Tools](#tools)
- [Model tuning (generate_content_config)](#model-tuning)
- [Structured input/output](#structured-inputoutput)
- [Context control (include_contents)](#context-control)
- [Planners](#planners)
- [Code execution](#code-execution)
- [Multiple models with LiteLLM](#multiple-models-with-litellm)

## Identity

- `name` (required): unique identifier. Used for delegation/routing. Avoid the reserved name `user`.
- `model` (required): string for Gemini (e.g. `"gemini-flash-latest"`, `"gemini-2.5-flash"`) or a `LiteLlm(...)` instance.
- `description` (recommended): concise summary of capability. Other agents read this to decide whether to delegate here. Be specific: "Handles current billing statements," not "Billing agent."

## Instructions and state templating

`instruction` tells the model its task, persona, constraints, when/why to use each tool, and output format. Be specific; use markdown and few-shot examples for complex tasks.

Inject session state and artifacts with braces:
- `{var}` — value of `state['var']`.
- `{artifact.var}` — text of artifact `var`.
- `{var?}` — optional; suppress the error if the key is missing (otherwise a missing key raises).

```python
instruction="Tell me about the city stored in {capital_city}."
```

`global_instruction` on the root agent applies to all agents in the system.

## Tools

Each item in `tools` may be:
- A plain Python function (auto-wrapped as `FunctionTool`).
- A `BaseTool` subclass instance.
- An `AgentTool` wrapping another agent (explicit agent-as-tool delegation).

Built-in tools:
```python
from google.adk.tools import google_search   # grounding via Google Search
root_agent = Agent(model="gemini-flash-latest", name="researcher",
                   instruction="Answer using search; stick to facts.",
                   tools=[google_search])
```

Agent-as-tool:
```python
from google.adk.tools import agent_tool
research_tool = agent_tool.AgentTool(agent=research_assistant)
writer = Agent(name="Writer", model="gemini-flash-latest",
               instruction="Use ResearchAssistant to gather info, then write.",
               tools=[research_tool])
```
`AgentTool` runs the wrapped agent synchronously within the caller's flow, forwards state/artifact changes back, and returns the wrapped agent's final response as the tool result.

## Model tuning

`generate_content_config` controls sampling and safety:

```python
from google.genai import types
Agent(
    # ...
    generate_content_config=types.GenerateContentConfig(
        temperature=0.2,
        max_output_tokens=250,
        safety_settings=[types.SafetySetting(
            category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
            threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE)],
    ),
)
```

### Retries on 429 (RESOURCE_EXHAUSTED)

```python
http_options=types.HttpOptions(
    retry_options=types.HttpRetryOptions(initial_delay=1, attempts=2))
```
Pass inside `generate_content_config.http_options`, or to a `Gemini(...)` model instance.

## Structured input/output

Use Pydantic `BaseModel`s.

- `input_schema`: the incoming user message must be a JSON string matching it.
- `output_schema`: the final response must be JSON matching it.
- `output_key`: save the final response text to `state[output_key]`.

```python
from pydantic import BaseModel, Field

class CapitalOutput(BaseModel):
    capital: str = Field(description="The capital of the country.")

agent = Agent(
    model="gemini-2.0-flash", name="capital_agent",
    instruction='Respond ONLY with JSON: {"capital": "..."}',
    output_schema=CapitalOutput,
    output_key="found_capital",
)
```

Setting `output_schema` generally disables tool use in the same agent (only specific newer models support both). If you need tools and structured output, separate them into different agents/steps.

## Context control

`include_contents` (default `'default'`):
- `'default'` — agent receives relevant conversation history.
- `'none'` — no prior history; the agent acts only on its instruction and the current turn's input. Useful for stateless steps.

## Planners

```python
from google.adk.planners import BuiltInPlanner, PlanReActPlanner
from google.genai import types

# Uses the model's native thinking (Gemini thinking models)
planner = BuiltInPlanner(thinking_config=types.ThinkingConfig(
    include_thoughts=True, thinking_budget=256))

# Structured plan -> action -> reasoning, for models without native thinking
planner = PlanReActPlanner()

Agent(model="gemini-2.5-pro-preview-03-25", name="planner_agent",
      instruction="...", planner=planner, tools=[...])
```

## Code execution

```python
from google.adk.code_executors import BuiltInCodeExecutor
Agent(name="calculator", model="gemini-2.0-flash",
      code_executor=BuiltInCodeExecutor(),
      instruction="Write and run Python to compute the result.")
```
In events, inspect `part.executable_code.code` and `part.code_execution_result.output`.

## Multiple models with LiteLLM

```python
from google.adk.models.lite_llm import LiteLlm

gpt_agent = Agent(model=LiteLlm(model="openai/gpt-4.1"), name="gpt_agent",
                  instruction="...", tools=[get_weather])
claude_agent = Agent(model=LiteLlm(model="claude-sonnet-4-6"), name="claude_agent",
                     instruction="...", tools=[get_weather])
```
Requires `pip install litellm` and the provider key in the environment (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, etc.). Tools and core logic stay identical across models.
