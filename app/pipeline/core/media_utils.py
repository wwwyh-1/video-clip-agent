from pathlib import Path

from app.pipeline.core.workflow import probe_media


def inspect_video(path: str | Path) -> dict:
    return probe_media(Path(path))
