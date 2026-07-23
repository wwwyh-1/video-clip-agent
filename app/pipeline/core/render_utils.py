from pathlib import Path

from app.pipeline.core.workflow import burn_subtitles


def burn(video: str | Path, subtitle: str | Path, output: str | Path):
    return burn_subtitles(Path(video), Path(subtitle), Path(output))
