from google.adk.agents import LlmAgent
from google.genai import types

from app.core import settings  # noqa: F401  (loads creds into env on import)
from app.core.models import MODEL_PRO, THINKING_LEVEL
from app.models.beat import EventList

from .prompt import BEAT_PARSER_PROMPT

root_agent = LlmAgent(
    name="beat_extractor",
    model=MODEL_PRO,
    description="Parses one screenplay scene into McKee beats (action/reaction), strictly from the source text.",
    instruction=BEAT_PARSER_PROMPT,
    output_schema=EventList,
    include_contents="none",
    generate_content_config=types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
    ),
)
