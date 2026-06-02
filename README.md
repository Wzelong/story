# story

A story engine for the Google Cloud Rapid Agent Hackathon (MongoDB track). It parses play
scripts into structured story elements — events, beats, characters — following Robert McKee's
*Story*, stores them in MongoDB Atlas, and grounds analysis with Atlas Vector Search.

Stack: Gemini 3 + Google Agent Development Kit (ADK) + MongoDB Atlas + FastAPI.

## Pipeline

Bottom-up extraction, beat = the smallest unit of an event ([diagram](docs/pipeline.png)):

```
script text
  -> normalize to plain text
  -> 1. split into scenes/chapters
  -> 2. beat extraction        (scene -> event{beats})   <- the sample agent in this repo
  -> 3. character extraction   (beats -> character store)
  -> 4. character analysis     (action -> expectation -> conflict -> reaction)
  -> 5. event analysis         (change before/after, label inciting/crisis/climax)
  -> store in MongoDB; ground 3-5 on a McKee principles store via Atlas Vector Search
```

Stage 2 (`beat_extractor`) is built and is the reference for how every other stage is written.

## Setup

Prerequisites: Python 3.12 (ADK does not support 3.14 yet), Node.js (the MongoDB MCP server
runs via `npx`), a MongoDB Atlas connection string, and a Gemini API key or a Vertex AI project.

```bash
cd backend
python3.12 -m venv .venv
./.venv/bin/pip install -r requirements.txt
cp .env.example .env.local      # then fill in credentials
```

Auth — pick one in `.env.local`:
- AI Studio key: `GOOGLE_GENAI_USE_VERTEXAI=false` and `GOOGLE_API_KEY=...`
- Vertex AI: `GOOGLE_GENAI_USE_VERTEXAI=true`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, then `gcloud auth application-default login`

`.env.local` holds only secrets and connection strings. Model ids and thinking level are code
constants in `app/core/models.py`, not env values.

## Run

```bash
cd backend
./.venv/bin/adk run agents/beat_extractor    # terminal: paste a scene, get EventList JSON
./.venv/bin/adk web                            # browser dev UI, pick the agent top-left
./.venv/bin/python -m evals.run_eval           # run on the sample, score against the gold
EVAL_FROM_FILE=1 ./.venv/bin/python -m evals.run_eval   # re-score cached output, no API call
```

## Stage 2 eval status (read this)

`run_eval` currently reports **FAIL**, and that is the expected, accepted state. Do not try to
make it PASS by tuning the prompt.

Against the Chinatown gold:
- line recall ~97.9%, line precision ~96.9%, 0 structure errors — the parse is essentially lossless.
- beats: ~35 predicted vs 24 in the gold — the only failing gate (beat-count window).

Why ~35 vs 24, and why we lock in:
- The gold's 24 is one human's *coarse* reading — it merges continuous volleys and repeated
  actions by changing tactic. That merge is a judgment call (some boundaries are debatable).
- Given a clean McKee definition, the model stably produces ~35 *finer* beats. That is a valid,
  more granular McKee segmentation, not an error.
- Segmentation is bistable: any instruction nudging the model to merge collapses output to ~10
  beats; 24 sits in the unstable middle. Wording the prompt to hit 24 overfits to this one scene
  and makes the agent brittle — the opposite of what we want.

So stage 2 is locked as a stable, lossless parser. Coarsening fine beats into 24-style McKee
tactic-beats is a separate judgment step (future stage 2b) that will be tested against this same
gold. The current `FAIL` becomes 2b's PASS target.

## Structure

```
backend/
  app/
    core/
      settings.py     # pydantic-settings: secrets + Google creds (loads .env.local)
      models.py       # MODEL_PRO / MODEL_FLASH / MODEL_FLASH_LITE / EMBEDDING_MODEL / THINKING_LEVEL
    models/
      beat.py         # pydantic domain schema: Action, Reaction, Beat, Event, EventList
  agents/
    beat_extractor/
      __init__.py     # from . import agent  (ADK discovery: exposes root_agent)
      agent.py        # LlmAgent: model + output_schema + thinking_level
      prompt.py       # the instruction string, kept out of agent.py
  evals/
    fixtures/         # chinatown_input.md (input) + chinatown_gold.json (gold answer)
    run_eval.py       # coverage + structure + alignment scoring against the gold
  main.py             # bare FastAPI placeholder (service layer comes later)
```

Dependency direction: `agents/* -> app.models + app.core`. `app.models` and `app.core` never
import agents. Later stages reuse the same models and settings.

## Skills (in `.claude/skills`)

Claude Code loads these automatically. Use them:
- `building-adk-agents` — how to define `LlmAgent`, tools, structured output; the project's
  model roster and the Gemini 3.x config rules (no temperature, use `thinking_level`).
- `writing-prompts` — how to write and iterate prompts. Read before touching any `prompt.py`.
- The MongoDB plugin (`mongodb@claude-plugins-official`) adds the MongoDB MCP server plus skills
  for connection, querying, schema design, and vector search. Configure it once:

```bash
claude plugin install mongodb@claude-plugins-official
cp .claude/settings.local.json.example .claude/settings.local.json   # add your Atlas URI
```

`.claude/settings.local.json` is gitignored and holds the connection string. No shell-profile or
machine-level changes are needed.

## Pattern for a new pipeline stage

Each stage is one ADK agent that does one stable transformation. Copy `beat_extractor` and:

1. Add or extend the pydantic schema in `app/models/` — this is both the output contract and the
   agent's `output_schema`. Define the shape once.
2. Create `agents/<stage>/` with `prompt.py`, `agent.py`, `__init__.py` (`from . import agent`).
3. In `agent.py`: pick a model from `app/core/models.py`, set `output_schema`, `include_contents="none"`
   for stateless single-turn steps, and `thinking_config(thinking_level=THINKING_LEVEL)`.
   Do not set `temperature` — Gemini 3.x is tuned for its defaults.
4. Add a fixture and an eval in `evals/` that scores the real thing you care about (coverage,
   structure, alignment), and iterate the prompt against it.

Conventions and hard-won lessons:
- Keep prompts minimal. These are reasoning models; piling on rules and edge cases makes them
  worse and unstable. State the principle, give one or two generic examples, trust the model.
- One transformation per stage. A pure parse (deterministic, no inference) and a judgment step
  (merging, labeling, analysis) belong in separate agents — combining them makes output oscillate.
- `output_schema` disables tools in an agent. Parse/analysis stages emit structured JSON; MongoDB
  persistence and vector-search grounding are their own steps/agents.
- Model ids and thinking level live in `app/core/models.py`. Secrets live in `.env.local`.
