from pydantic import BaseModel, Field


class Action(BaseModel):
    character: str = Field(description="人物 — the acting character's name, verbatim from the script.")
    behavior: str = Field(default="", description="动作 — stage directions describing what the character does.")
    dialogue: str = Field(default="", description="语言 — the character's spoken lines, verbatim, including parentheticals.")
    psychology: str = Field(default="", description="心理活动 — inner thought, only if the text states it literally; otherwise empty.")


class Reaction(BaseModel):
    character: str = Field(description="人物 — the reacting character's name, verbatim from the script.")
    behavior: str = Field(default="", description="动作 — stage directions describing the reaction.")
    dialogue: str = Field(default="", description="语言 — the reacting character's spoken lines, verbatim.")
    psychology: str = Field(default="", description="心理活动 — inner thought, only if stated literally; otherwise empty.")
    external_response: str = Field(default="", description="外界响应 — environmental or third-party events impinging on the beat, only if stated.")


class Beat(BaseModel):
    beat_id: str = Field(description="Sequential id within the event, e.g. b01, b02.")
    action: Action
    reaction: Reaction
    source_text: str = Field(description="原文 — the verbatim original lines of this beat, in script order, newline-joined, including character labels.")


class Event(BaseModel):
    event_id: str = Field(description="Short semantic slug derived from the scene title.")
    time: str = Field(default="", description="时间 — time of day from the scene heading.")
    place: str = Field(default="", description="地点 — location(s) from the scene slugs, normalized into one string.")
    beats: list[Beat] = Field(default_factory=list, description="节拍集 — ordered beats of the event.")


class EventList(BaseModel):
    events: list[Event]
