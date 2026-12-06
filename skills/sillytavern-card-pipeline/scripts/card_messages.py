"""Shared CLI language selection, independent of editable card content."""
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve()
language = "zh-CN"


def select(override=None):
    global language
    record = SCRIPT.parents[3] / ".tavernweave-language.json"
    choice = override or (json.loads(record.read_text(encoding="utf-8-sig"))["language"] if record.is_file() else "zh-CN")
    if choice not in ("en", "zh-CN"):
        raise ValueError(f"invalid installation language: {choice}")
    language = choice


def tr(key, **fields):
    path = SCRIPT.parents[1] / "assets" / "i18n" / f"messages.{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))[key].format(**fields)
