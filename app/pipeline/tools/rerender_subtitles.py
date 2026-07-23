from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from app.pipeline.core.workflow import rerender_subtitles
def fix_srt_line_breaks(content: str) -> str:
    """
    修复 SRT 文件中字幕文本内的换行问题。
    
    SRT 格式规范：
    - 字幕序号和空行之间的文本是字幕内容
    - 字幕文本内的换行会被渲染为实际换行
    - 长句子被换行截断会导致显示不全
    
    修复策略：
    1. 合并字幕文本内的换行（将多行文本合并为一行）
    2. 保留 SRT 格式结构不变
    """
    lines = content.split("\n")
    result = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # 检查是否是时间轴行（包含 -->）
        if "-->" in line:
            result.append(line)
            i += 1
            # 收集字幕文本（可能有多行，直到遇到空行或下一个序号）
            text_lines = []
            while i < len(lines) and lines[i].strip() != "" and not lines[i].strip().isdigit() and "-->" not in lines[i]:
                text_lines.append(lines[i].strip())
                i += 1
            # 合并文本行，用空格连接
            if text_lines:
                merged = " ".join(text_lines)
                # 替换 \N 为空格（ASS 换行符）
                merged = merged.replace("\\N", " ").replace("\\n", " ")
                # 替换多个空格为单个空格
                merged = re.sub(r"\s+", " ", merged).strip()
                result.append(merged)
            continue
        result.append(line)
        i += 1
    return "\n".join(result)
def main() -> None:
    parser = argparse.ArgumentParser(description="重新烧录人工编辑后的字幕，不重新 ASR，不重新剪辑")
    parser.add_argument("--job_id", required=True)
    parser.add_argument("--fix-line-breaks", action="store_true", default=True,
                        help="自动修复字幕文本内的换行问题（默认开启）")
    args = parser.parse_args()
    
    # 如果启用了换行修复，先处理字幕文件
    if args.fix_line_breaks:
        jobs_dir = Path(__file__).resolve().parents[3] / "data" / "jobs"
        job_dir = jobs_dir / args.job_id
        sub_dir = job_dir / "work" / "subtitles"
        
        # 处理 subtitle_edited.srt（如果存在）
        edited_srt = sub_dir / "subtitle_edited.srt"
        if edited_srt.exists():
            content = edited_srt.read_text(encoding="utf-8")
            fixed = fix_srt_line_breaks(content)
            if fixed != content:
                edited_srt.write_text(fixed, encoding="utf-8")
                print(f"[fix] 已修复 subtitle_edited.srt 中的换行问题")
        
        # 处理 subtitle_draft.srt（如果存在）
        draft_srt = sub_dir / "subtitle_draft.srt"
        if draft_srt.exists():
            content = draft_srt.read_text(encoding="utf-8")
            fixed = fix_srt_line_breaks(content)
            if fixed != content:
                draft_srt.write_text(fixed, encoding="utf-8")
                print(f"[fix] 已修复 subtitle_draft.srt 中的换行问题")
    
    result = rerender_subtitles(args.job_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()