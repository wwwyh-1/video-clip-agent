from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.pipeline.core.workflow import normalize_existing_subtitles


def main() -> None:
    parser = argparse.ArgumentParser(description="规范化字幕为简体中文并重新烧录，不重新 ASR，不重新剪辑")
    parser.add_argument("--job_id", required=True)
    parser.add_argument("--no_overwrite", action="store_true", help="只输出 subtitle_normalized.srt，不覆盖 subtitle_draft.srt")
    parser.add_argument("--no_rerender", action="store_true", help="只规范化字幕，不重新烧录 final_with_subtitle.mp4")
    args = parser.parse_args()
    result = normalize_existing_subtitles(
        args.job_id,
        overwrite_draft=not args.no_overwrite,
        rerender=not args.no_rerender,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
