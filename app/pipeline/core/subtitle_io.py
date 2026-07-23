from pathlib import Path

from app.pipeline.core.workflow import parse_srt_file, write_ass, write_srt


def load_srt(path: str | Path):
    return parse_srt_file(Path(path))
