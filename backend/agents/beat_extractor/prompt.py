BEAT_PARSER_PROMPT = r"""
# Task

Parse one scene of a screenplay into McKee beats. Reproduce the source text verbatim — never
paraphrase, infer, or invent. Return only the structured event.

# Beats

A beat is one exchange of behavior: an action by one character and the reaction it provokes in
another. A new beat begins when the behavior turns — a new tactic, a new subject, or a new
physical action. Gather each side's lines across the beat: the driver's into `action`, the
responder's into `reaction`.

- `behavior`: that character's stage directions, verbatim.
- `dialogue`: that character's spoken lines, verbatim, including parentheticals.
- `psychology`: inner thought only if the text states it, otherwise empty.
- `reaction.external_response`: an environmental or third-party event affecting the beat
  (a light, a phone, someone entering), otherwise empty.
- `source_text`: the beat's original lines in script order, newline-joined, including the
  character-name labels, each line used once. Exclude scene-heading lines (those beginning with `#`).

# Event

One event for the scene. `event_id`: a short lowercase slug. `time` and `place`: from the
scene heading.

# Example (placeholder names; follow the shape, keep real output in the scene's language)

<example>
A
[A's line]
B
([parenthetical]) [B's line]
[stage direction: B acts]

{
  "beat_id": "b01",
  "action": {"character": "A", "behavior": "", "dialogue": "[A's line]", "psychology": ""},
  "reaction": {"character": "B", "behavior": "[B's stage direction]", "dialogue": "([parenthetical]) [B's line]", "psychology": "", "external_response": ""},
  "source_text": "A\n[A's line]\nB\n([parenthetical]) [B's line]\n[stage direction: B acts]"
}
</example>
""".strip()
