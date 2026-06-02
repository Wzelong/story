# Multi-agent systems

Compose specialized agents. Two ways to combine them: LLM-driven delegation (`sub_agents`) and deterministic workflow agents (Sequential/Loop/Parallel).

- [Automatic delegation with sub_agents](#automatic-delegation)
- [Workflow agents](#workflow-agents)
  - [SequentialAgent](#sequentialagent)
  - [LoopAgent](#loopagent)
  - [ParallelAgent](#parallelagent)
- [Communication between agents](#communication)
- [Common patterns](#common-patterns)

## Automatic delegation

Pass specialists as `sub_agents` to a coordinator `LlmAgent`. The coordinator's LLM reads each sub-agent's `description` and may emit `transfer_to_agent(agent_name=...)` to hand off the turn.

```python
greeting_agent = Agent(model="gemini-flash-latest", name="greeting_agent",
    instruction="Your ONLY task is to greet using the 'say_hello' tool.",
    description="Handles simple greetings and hellos.", tools=[say_hello])
farewell_agent = Agent(model="gemini-flash-latest", name="farewell_agent",
    instruction="Your ONLY task is to say goodbye using 'say_goodbye'.",
    description="Handles simple farewells and goodbyes.", tools=[say_goodbye])

coordinator = Agent(
    name="weather_agent_v2", model="gemini-flash-latest",
    description="Main coordinator: weather, greetings, farewells.",
    instruction="Handle weather with get_weather yourself. "
                "Delegate greetings to greeting_agent, farewells to farewell_agent.",
    tools=[get_weather],
    sub_agents=[greeting_agent, farewell_agent],
)
```

For delegation to work: give each sub-agent a distinct, specific `description`, and tell the coordinator in its `instruction` when to delegate. An agent instance can have only one parent.

`sub_agents` (LLM decides routing) vs `AgentTool` (caller explicitly invokes a wrapped agent like a tool — see [agents.md](agents.md)).

## Workflow agents

Deterministic orchestrators — they run sub-agents on a fixed pattern with no LLM deciding the flow. (In ADK 2.0+, graph-based and dynamic workflows supersede these for complex logic, but these remain the simplest building blocks.)

### SequentialAgent

Runs sub-agents in order, sharing one `InvocationContext`. Pass data forward with `output_key` → `{key}` templating.

```python
from google.adk.agents import SequentialAgent
pipeline = SequentialAgent(name="CodePipeline",
    sub_agents=[code_writer, code_reviewer, code_refactorer])
# writer output_key="generated_code"; reviewer reads {generated_code}, etc.
```

### LoopAgent

Repeats its sub-agents until `max_iterations` or a sub-agent escalates. ADK does NOT decide when to stop — you must provide termination.

```python
from google.adk.agents import LoopAgent
refinement = LoopAgent(name="RefinementLoop",
    sub_agents=[critic, reviser], max_iterations=5)
```

Escalate to break the loop early — typically via a tool that sets `tool_context.actions.escalate = True`, or a small `BaseAgent` that yields an event with `escalate=True`:

```python
from google.adk.tools.tool_context import ToolContext
def exit_loop(tool_context: ToolContext):
    """Call ONLY when no further changes are needed."""
    tool_context.actions.escalate = True
    return {}
```

### ParallelAgent

Runs sub-agents concurrently in isolated branches. They do NOT share conversation history, but DO share `session.state` — have each write a distinct key, then gather downstream.

```python
from google.adk.agents import ParallelAgent, SequentialAgent
gather = ParallelAgent(name="ConcurrentFetch",
    sub_agents=[fetch_api1, fetch_api2])           # write api1_data, api2_data
workflow = SequentialAgent(name="FetchAndSynthesize",
    sub_agents=[gather, synthesizer])              # synthesizer reads both keys
```

## Communication

- **Shared state** — earlier agent writes (often via `output_key`), later agent reads `{key}` in its instruction or `ctx.session.state` in code. Primary channel for pipelines.
- **LLM delegation** — `transfer_to_agent` via `sub_agents` + `AutoFlow`.
- **AgentTool** — synchronous, explicit invocation as a tool.

## Common patterns

- **Coordinator/dispatcher** — `LlmAgent` routes to specialist `sub_agents` by `description`.
- **Sequential pipeline** — `SequentialAgent`; each step reads the prior step's `output_key`.
- **Parallel fan-out / gather** — `ParallelAgent` inside a `SequentialAgent`; concurrent writes to distinct state keys, then a synthesizer.
- **Hierarchical decomposition** — multi-level tree; parents delegate via `AgentTool` or transfer, results bubble up.
- **Generate-and-review** — `SequentialAgent[generator, reviewer]` sharing state.
- **Iterative refinement** — `LoopAgent[refiner, checker, stop_checker]`; checker escalates when quality passes.
- **Human-in-the-loop** — a custom tool that pauses for external/human input and returns the decision.

### Custom orchestration (BaseAgent)

When no template fits (e.g. conditional regeneration based on a sub-agent's result), subclass `BaseAgent` and implement `_run_async_impl`, calling sub-agents and yielding their events:

```python
async def _run_async_impl(self, ctx):
    async for event in self.story_generator.run_async(ctx):
        yield event
    if ctx.session.state.get("tone_check_result") == "negative":
        async for event in self.story_generator.run_async(ctx):  # regenerate
            yield event
```
Store sub-agents as instance attributes and pass them to `super().__init__(sub_agents=[...])` so the framework knows the hierarchy.
