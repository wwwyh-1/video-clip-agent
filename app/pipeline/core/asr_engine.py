from pathlib import Path

from app.pipeline.core.workflow import _transcribe_with_faster_whisper


def transcribe(path: str | Path):
    return _transcribe_with_faster_whisper(Path(path))
