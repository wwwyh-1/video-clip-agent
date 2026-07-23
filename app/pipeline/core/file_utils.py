from pathlib import Path

from app.pipeline.core.workflow import read_json, write_json, write_text


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
