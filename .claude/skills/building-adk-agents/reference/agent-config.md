# Agent Config (no-code YAML agents)

Experimental. Define an ADK agent in a YAML file instead of Python. Gemini models only; Python install required. Some ADK tools are not fully supported.

## Create and run

```bash
adk create --type=config my_agent   # generates my_agent/root_agent.yaml + .env
```

Set credentials in `my_agent/.env` (see SKILL.md auth section). Then from inside `my_agent/`:
- `adk web` — dev UI
- `adk run` — terminal
- `adk api_server` — service

## Basic config

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/google/adk-python/refs/heads/main/src/google/adk/agents/config_schemas/AgentConfig.json
name: assistant_agent
model: gemini-flash-latest
description: A helper agent that answers questions.
instruction: You are an agent that answers users' questions.
```

## Built-in tool

```yaml
name: search_agent
model: gemini-flash-latest
description: Performs Google searches and answers about the results.
instruction: Perform Google search queries and answer questions about the results.
tools:
  - name: google_search
```

## Custom tool (Python function referenced by path)

```yaml
agent_class: LlmAgent
model: gemini-flash-latest
name: prime_agent
description: Checks whether numbers are prime.
instruction: |
  Call the check_prime tool with a list of integers. Never decide manually.
tools:
  - name: my_module.check_prime
```

## Sub-agents

```yaml
agent_class: LlmAgent
model: gemini-flash-latest
name: root_agent
description: Tutoring assistant for code and math.
instruction: |
  Delegate coding questions to code_tutor_agent and math to math_tutor_agent.
sub_agents:
  - config_path: code_tutor_agent.yaml
  - config_path: math_tutor_agent.yaml
```

## Load programmatically

```python
from google.adk.agents import config_agent_utils
agent = config_agent_utils.from_config("my_agent/root_agent.yaml")
```

## Known limitations

- Gemini models only (third-party integration in progress).
- Tools/code in Python (and Java) only.
- Not all ADK tools fully supported; `LangGraphAgent` and `A2aAgent` types unsupported.

For full syntax see the ADK Agent Config reference and the `adk-python` samples repo.
