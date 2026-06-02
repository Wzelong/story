import asyncio
import os
import sys
from pathlib import Path

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.beat_extractor.agent import root_agent
from app.models.beat import Beat, Event, EventList

FIXTURES = Path(__file__).parent / "fixtures"
INPUT = FIXTURES / "chinatown_input.md"
GOLD = FIXTURES / "chinatown_gold.json"
CACHE = Path(__file__).parent / "out" / "last_pred.json"

_DROP = set('*“”"\'「」『』 \t　')

BEAT_FIELDS = [
    ("action", "character"),
    ("action", "behavior"),
    ("action", "dialogue"),
    ("reaction", "character"),
    ("reaction", "behavior"),
    ("reaction", "dialogue"),
    ("reaction", "external_response"),
]


def norm(s: str) -> str:
    return "".join(c for c in s if c not in _DROP)


def lines_of(source_text: str, names: set[str] = frozenset()) -> list[str]:
    out = []
    for raw in source_text.splitlines():
        n = norm(raw)
        if not n or raw.lstrip().startswith("#") or n in names:
            continue
        out.append(n)
    return out


def character_names(*beat_lists: list[Beat]) -> set[str]:
    names = set()
    for beats in beat_lists:
        for b in beats:
            names |= {norm(b.action.character), norm(b.reaction.character)}
    return names - {""}


async def run_agent(scene: str) -> EventList:
    app_name = "beat_eval"
    session_service = InMemorySessionService()
    await session_service.create_session(app_name=app_name, user_id="u", session_id="s")
    runner = Runner(agent=root_agent, app_name=app_name, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part(text=scene)])
    final = ""
    async for event in runner.run_async(user_id="u", session_id="s", new_message=content):
        if event.is_final_response() and event.content:
            final = event.content.parts[0].text
    return EventList.model_validate_json(final)


def field_value(beat: Beat, group: str, key: str) -> str:
    return getattr(getattr(beat, group), key)


def align(pred: list[Beat], gold: list[Beat], names: set[str]) -> list[tuple[Beat, Beat | None]]:
    pred_lines = [set(lines_of(b.source_text, names)) for b in pred]
    pairs = []
    for gb in gold:
        gl = set(lines_of(gb.source_text, names))
        best_i, best_overlap = -1, 0
        for i, pl in enumerate(pred_lines):
            overlap = len(gl & pl)
            if overlap > best_overlap:
                best_i, best_overlap = i, overlap
        pairs.append((gb, pred[best_i] if best_i >= 0 else None))
    return pairs


def coverage(pred: list[Beat], gold: list[Beat], names: set[str]) -> tuple[float, float, int]:
    gold_lines = set(line for b in gold for line in lines_of(b.source_text, names))
    pred_counts: dict[str, int] = {}
    for b in pred:
        for line in lines_of(b.source_text, names):
            pred_counts[line] = pred_counts.get(line, 0) + 1
    pred_lines = set(pred_counts)
    recall = len(gold_lines & pred_lines) / len(gold_lines) if gold_lines else 0.0
    precision = len(gold_lines & pred_lines) / len(pred_lines) if pred_lines else 0.0
    duplicates = sum(1 for n in pred_counts.values() if n > 1)
    return recall, precision, duplicates


def structure_errors(beats: list[Beat]) -> list[str]:
    errs = []
    for b in beats:
        if not b.source_text.strip():
            errs.append(f"{b.beat_id}: empty source_text")
        if b.action.character and b.action.character == b.reaction.character:
            errs.append(f"{b.beat_id}: action and reaction same character")
    return errs


def score(pred_ev: Event, gold_ev: Event) -> bool:
    pred, gold = pred_ev.beats, gold_ev.beats
    names = character_names(pred, gold)
    recall, precision, dup = coverage(pred, gold, names)
    errs = structure_errors(pred)

    matched = total = 0
    for gb, pb in align(pred, gold, names):
        if pb is None:
            continue
        for group, key in BEAT_FIELDS:
            total += 1
            if field_value(pb, group, key) == field_value(gb, group, key):
                matched += 1
    aligned = matched / total if total else 0.0

    lo, hi = round(len(gold) * 0.8), round(len(gold) * 1.2)
    count_ok = lo <= len(pred) <= hi

    print(f"beats: pred={len(pred)} gold={len(gold)} (target {lo}-{hi}) {'ok' if count_ok else 'OFF'}")
    print(f"line recall:    {recall:.1%}")
    print(f"line precision: {precision:.1%}")
    print(f"structure errors: {len(errs)}")
    for e in errs[:10]:
        print(f"  - {e}")
    print(f"aligned field match: {aligned:.1%}  (duplicate content lines: {dup})")

    happy = recall >= 0.95 and precision >= 0.95 and not errs and count_ok
    print("\n" + ("PASS" if happy else "FAIL"))
    return happy


def main() -> int:
    gold = EventList.model_validate_json(GOLD.read_text(encoding="utf-8"))
    if os.getenv("EVAL_FROM_FILE") and CACHE.exists():
        pred = EventList.model_validate_json(CACHE.read_text(encoding="utf-8"))
        print("(scoring cached prediction)")
    else:
        pred = asyncio.run(run_agent(INPUT.read_text(encoding="utf-8")))
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(pred.model_dump_json(indent=2), encoding="utf-8")
    return 0 if score(pred.events[0], gold.events[0]) else 1


if __name__ == "__main__":
    sys.exit(main())
