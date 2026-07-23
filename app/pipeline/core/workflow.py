from __future__ import annotations
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from app.config import REGRESSION_CLIPS, REGRESSION_INPUT_DIR, Config
from app.pipeline.core.subtitle_normalizer import (
    language_check_for_items,
    normalize_subtitle_items,
    normalize_subtitle_payload,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
JOBS_DIR = Path(os.getenv("VIDEO_EDIT_JOBS_DIR", str(PROJECT_ROOT / "data" / "jobs")))


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def existing_file(path):
    path = Path(path)
    return str(path) if path.exists() else ""


@dataclass
class PipelineContext:
    job_id: str
    job_dir: Path
    input_dir: Path
    clips: list[str]

    @property
    def work_dir(self) -> Path:
        return self.job_dir / "work"

    @property
    def output_dir(self) -> Path:
        return self.job_dir / "output"

    @property
    def reports_dir(self) -> Path:
        return self.job_dir / "reports"


def create_context(input_dir=None, use_regression_inputs=False, job_id=None):
    if use_regression_inputs or not input_dir:
        source = Path(REGRESSION_INPUT_DIR)
        clips = sorted(
            p.name for p in source.iterdir()
            if p.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".webm"}
        )
    else:
        source = Path(input_dir)
        clips = sorted(
            p.name for p in source.iterdir()
            if p.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".webm"}
        )
    if not job_id:
        job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    return PipelineContext(job_id=job_id, job_dir=JOBS_DIR / job_id, input_dir=source, clips=clips)


def ensure_job_dirs(ctx):
    for rel in ["work", "output", "reports", "work/cuts", "work/subtitles", "work/render", "input"]:
        (ctx.job_dir / rel).mkdir(parents=True, exist_ok=True)


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_time(sec):
    cs = int(round(sec * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def wrap_subtitle_text(text, max_chars=18):
    """将字幕文本按最大字符数换行，最多 2 行"""
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) <= max_chars:
        return text
    # 第一行取 max_chars，剩余部分如果仍超长则截断
    line1 = text[:max_chars]
    remainder = text[max_chars:]
    if len(remainder) > max_chars:
        line2 = remainder[:max_chars - 3] + "..."
    else:
        line2 = remainder
    return line1 + "\\n" + line2


def _adaptive_fontsize(text):
    """根据文本长度返回自适应字号，文本越多字号越小"""
    length = len(text)
    if length <= 8:
        return 48
    elif length <= 16:
        return 40
    elif length <= 24:
        return 34
    elif length <= 36:
        return 28
    else:
        return 22


def write_srt(path, subtitles):
    blocks = []
    for idx, sub in enumerate(subtitles, 1):
        blocks.append(
            f"{idx}\n"
            f"{srt_time(sub['start'])} --> {srt_time(sub['end'])}\n"
            f"{wrap_subtitle_text(sub.get('text', ''))}\n"
        )
    write_text(path, "\n".join(blocks))


def write_ass(path, subtitles):
    # 使用与输出视频一致的分辨率（720x1280 竖屏）
    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 720",
        "PlayResY: 1280",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Microsoft YaHei,36,&H00FFFFFF,&H00111111,&H80000000,1,0,0,0,100,100,0,0,1,3,2,2,20,20,80,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]) + "\n"
    lines = [header]
    for sub in subtitles:
        text = wrap_subtitle_text(sub.get("text", "")).replace("\\n", "\\N")
        # 自适应字号：创建临时 Style 覆盖默认字号
        font_size = _adaptive_fontsize(sub.get("text", ""))
        style_tag = f"{{\\fs{font_size}}}"
        lines.append(
            f"Dialogue: 0,{ass_time(sub['start'])},{ass_time(sub['end'])},Default,,0,0,0,,{style_tag}{text}\n"
        )
    write_text(path, "".join(lines))


def parse_srt_file(path):
    text = Path(path).read_text(encoding="utf-8")
    items = []
    pattern = re.compile(
        r"\\d+\\s+(\\d\\d:\\d\\d:\\d\\d,\\d\\d\\d)\\s+-->\\s+(\\d\\d:\\d\\d:\\d\\d,\\d\\d\\d)\\s+(.+?)(?=\\n\\s*\\n|\\Z)",
        re.S,
    )

    def to_sec(t):
        h, m, rest = t.split(":")
        s, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000

    for match in pattern.finditer(text):
        items.append({
            "start": to_sec(match.group(1)),
            "end": to_sec(match.group(2)),
            "text": " ".join(match.group(3).splitlines()).strip(),
        })
    return items


def burn_subtitles(video, subtitle, output):
    sub = str(Path(subtitle).resolve()).replace("\\", "/").replace(":", "\\:")
    cmd = [
        ffmpeg(), "-y",
        "-i", str(video),
        "-vf", f"subtitles='{sub}'",
        "-c:v", "libx264",
        "-c:a", "copy",
        "-pix_fmt", "yuv420p",
        str(output),
    ]
    result = run_cmd(cmd, timeout=600)
    if result.returncode != 0 or not Path(output).exists():
        raise RuntimeError(f"subtitle burn failed: {result.stderr}")
    return {"output": str(output), "size": Path(output).stat().st_size}


def rerender_subtitles(job_id):
    ctx = PipelineContext(
        job_id=job_id,
        job_dir=JOBS_DIR / job_id,
        input_dir=Path(REGRESSION_INPUT_DIR),
        clips=list(REGRESSION_CLIPS),
    )
    video = ctx.output_dir / "final_no_subtitle.mp4"
    if not video.exists():
        raise FileNotFoundError(str(video))
    edited = ctx.work_dir / "subtitles" / "subtitle_edited.srt"
    draft = ctx.work_dir / "subtitles" / "subtitle_draft.srt"
    selected = edited if edited.exists() else draft
    if not selected.exists():
        raise FileNotFoundError(str(selected))
    items = parse_srt_file(selected)
    ass = (
        ctx.work_dir / "subtitles" / "subtitle_edited.ass"
        if edited.exists()
        else ctx.work_dir / "subtitles" / "subtitle_draft.ass"
    )
    write_ass(ass, items)
    result = burn_subtitles(video, ass, ctx.output_dir / "final_with_subtitle.mp4")
    return result


def ffmpeg():
    env = os.getenv("FFMPEG_PATH")
    if env:
        return env
    root = Path(__file__).resolve().parent.parent.parent  # project root

    candidates = [
        # 1) 项目内置 ffmpeg
        str(root / "ffmpeg" / "bin" / "ffmpeg.exe"),
        str(root / "ffmpeg" / "bin" / "ffmpeg"),
        # 2) Windows 常见安装路径
        str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "ffmpeg" / "bin" / "ffmpeg.exe"),
        str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "ffmpeg" / "ffmpeg.exe"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "ffmpeg" / "bin" / "ffmpeg.exe"),
        # 3) Winget / Scoop / Chocolatey 安装路径
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "scoop" / "apps" / "ffmpeg" / "current" / "bin" / "ffmpeg.exe"),
        str(Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "chocolatey" / "bin" / "ffmpeg.exe"),
        # 4) 父目录及常见位置
        str(root.parent / "ffmpeg" / "bin" / "ffmpeg.exe"),
        # 5) 各磁盘根目录常见位置
        *[f"{d}:/environment/ffmpeg/bin/ffmpeg.exe" for d in _list_drives()],
        *[f"{d}:/soft/ffmpeg/bin/ffmpeg.exe" for d in _list_drives()],
        *[f"{d}:/ffmpeg/bin/ffmpeg.exe" for d in _list_drives()],
    ]

    for c in candidates:
        if Path(c).is_file():
            return c

    # 6) Winget 包目录（模糊搜索）
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget.is_dir():
        for exe in winget.rglob("bin/ffmpeg.exe"):
            return str(exe)

    # 7) PATH 中查找
    via_path = shutil.which("ffmpeg")
    if via_path:
        return via_path
    via_path = shutil.which("ffmpeg.exe")
    if via_path:
        return via_path
    return "ffmpeg"


def ffprobe():
    env = os.getenv("FFPROBE_PATH")
    if env:
        return env
    root = Path(__file__).resolve().parent.parent.parent  # project root

    candidates = [
        # 1) 项目内置 ffprobe
        str(root / "ffmpeg" / "bin" / "ffprobe.exe"),
        str(root / "ffmpeg" / "bin" / "ffprobe"),
        # 2) Windows 常见安装路径
        str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "ffmpeg" / "bin" / "ffprobe.exe"),
        str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "ffmpeg" / "ffprobe.exe"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "ffmpeg" / "bin" / "ffprobe.exe"),
        # 3) Winget / Scoop / Chocolatey 安装路径
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "scoop" / "apps" / "ffmpeg" / "current" / "bin" / "ffprobe.exe"),
        str(Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "chocolatey" / "bin" / "ffprobe.exe"),
        # 4) 父目录及常见位置
        str(root.parent / "ffmpeg" / "bin" / "ffprobe.exe"),
        # 5) 各磁盘根目录常见位置
        *[f"{d}:/environment/ffmpeg/bin/ffprobe.exe" for d in _list_drives()],
        *[f"{d}:/soft/ffmpeg/bin/ffprobe.exe" for d in _list_drives()],
        *[f"{d}:/ffmpeg/bin/ffprobe.exe" for d in _list_drives()],
    ]

    for c in candidates:
        if Path(c).is_file():
            return c

    # 6) Winget 包目录（模糊搜索）
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget.is_dir():
        for exe in winget.rglob("bin/ffprobe.exe"):
            return str(exe)

    # 7) PATH 中查找
    via_path = shutil.which("ffprobe")
    if via_path:
        return via_path
    via_path = shutil.which("ffprobe.exe")
    if via_path:
        return via_path
    return "ffprobe"


def _list_drives():
    """返回系统中所有可访问的盘符（如 'D', 'C'）"""
    drives = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        p = Path(f"{letter}:/")
        if p.exists():
            drives.append(letter)
    return drives


def run_cmd(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


# ========== 工具函数（被 core 子模块引用） ==========

def overlap(a_start, a_end, b_start, b_end):
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def subtract_ranges(base_ranges, cut_ranges):
    result = []
    for base_start, base_end in base_ranges:
        remaining = [(base_start, base_end)]
        for cut_start, cut_end in cut_ranges:
            new_remaining = []
            for r_start, r_end in remaining:
                if cut_end <= r_start or cut_start >= r_end:
                    new_remaining.append((r_start, r_end))
                else:
                    if r_start < cut_start:
                        new_remaining.append((r_start, cut_start))
                    if cut_end < r_end:
                        new_remaining.append((cut_end, r_end))
            remaining = new_remaining
        result.extend(remaining)
    return result


def probe_media(path):
    path = Path(path)
    cmd = [ffprobe(), "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    result = run_cmd(cmd, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    data = json.loads(result.stdout)
    duration = 0.0
    fmt_info = data.get("format", {})
    if "duration" in fmt_info:
        duration = float(fmt_info["duration"])
    width, height, codec = 0, 0, ""
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            width = int(stream.get("width", 0))
            height = int(stream.get("height", 0))
            codec = stream.get("codec_name", "")
            break
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    return {"duration": duration, "width": width, "height": height, "codec": codec, "has_audio": has_audio}


def _transcribe_with_faster_whisper(video_path):
    video_path = Path(video_path)
    audio_path = video_path.with_suffix(".wav")
    # Extract audio
    cmd = [ffmpeg(), "-y", "-i", str(video_path), "-vn", "-ar", "16000", "-ac", "1",
           "-f", "wav", str(audio_path)]
    result = run_cmd(cmd, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"Audio extraction failed: {result.stderr}")
    # Load .env config
    from app.config import Config
    Config.from_env()
    from faster_whisper import WhisperModel
    model = WhisperModel(Config.ASR_MODEL_SIZE, device=Config.ASR_DEVICE, compute_type=Config.ASR_COMPUTE_TYPE)
    segments_iter, info = model.transcribe(
        str(audio_path), language=Config.ASR_LANGUAGE,
        vad_filter=Config.ASR_VAD_FILTER, word_timestamps=Config.ASR_WORD_TIMESTAMPS,
        beam_size=Config.ASR_BEAM_SIZE,
    )
    segments = []
    for seg in segments_iter:
        segments.append({"start": seg.start, "end": seg.end, "text": seg.text.strip()})
    return segments


def _text_similarity(a, b):
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a, b).ratio()


def _is_aborted_repeat(first, second):
    """判断前一句是否为紧接着完整重说的卡顿/废句。"""
    from difflib import SequenceMatcher

    def normalize(text):
        return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]", "", text or "").lower()

    first_text = normalize(first)
    second_text = normalize(second)
    if len(first_text) < 2 or len(first_text) > 16 or len(second_text) < len(first_text):
        return False
    if first_text == second_text or first_text in second_text:
        return True

    prefix_length = 0
    for left, right in zip(first_text, second_text):
        if left != right:
            break
        prefix_length += 1
    matched = sum(block.size for block in SequenceMatcher(None, first_text, second_text).get_matching_blocks())
    coverage = matched / len(first_text)
    return prefix_length >= 3 and len(second_text) >= len(first_text) + 2 and coverage >= 0.72


def _merge_segments(segments, gap_threshold):
    if not segments:
        return segments
    merged = [segments[0].copy()]
    for seg in segments[1:]:
        prev = merged[-1]
        gap = seg["source_start"] - prev["source_end"]
        if gap <= gap_threshold and seg["clip_id"] == prev["clip_id"]:
            prev["source_end"] = max(prev["source_end"], seg["source_end"])
            prev["text"] = prev["text"] + " " + seg["text"]
        else:
            merged.append(seg.copy())
    return merged


def _remove_overlapping_cuts(plan):
    result = []
    for candidate in plan:
        overlaps = False
        for existing in result:
            ov = overlap(candidate["source_start"], candidate["source_end"],
                        existing["source_start"], existing["source_end"])
            if ov > 0.3:
                overlaps = True
                break
        if not overlaps:
            result.append(candidate)
    return result


def _find_clip_path(ctx, clip_id):
    manifest = read_json(ctx.work_dir / "media" / "media_manifest.json", {})
    if manifest:
        for asset in manifest.get("assets", []):
            if asset.get("clip_id") == clip_id:
                return asset.get("path") or asset.get("job_input_path") or str(ctx.input_dir / asset["file_name"])
    # Fallback: scan input dir
    for f in ctx.clips:
        if f.startswith(clip_id.replace("clip", "clip")):
            return str(ctx.input_dir / f)
    return str(ctx.input_dir / ctx.clips[0])


# ========== 15 个 Step 函数 ==========

def step01_create_job(ctx):
    ensure_job_dirs(ctx)
    meta = {
        "job_id": ctx.job_id, "created_at": now_iso(),
        "clips": ctx.clips, "pipeline_version": "2.0",
    }
    write_json(ctx.job_dir / "pipeline_meta.json", meta)
    # Update or create job.json
    job_json_path = ctx.job_dir / "job.json"
    if job_json_path.exists():
        job_info = json.loads(job_json_path.read_text(encoding="utf-8"))
    else:
        job_info = {"job_id": ctx.job_id, "created_at": now_iso()}
    job_info["status"] = "running"
    job_info["clips"] = [
        {"clip_id": f"clip{i+1:02d}", "file_name": name,
         "source_path": str(ctx.input_dir / name),
         "job_input_path": str(ctx.input_dir / name)}
        for i, name in enumerate(ctx.clips)
    ]
    write_json(job_json_path, job_info)
    print(f"PROGRESS:5 Job created {ctx.job_id}")
    return meta


def step02_media_ingest(ctx):
    media_list = []
    for i, clip_name in enumerate(ctx.clips):
        clip_path = ctx.input_dir / clip_name
        if not clip_path.exists():
            raise FileNotFoundError(f"Clip not found: {clip_path}")
        dest = ctx.job_dir / "input" / clip_name
        if dest != clip_path and not dest.exists():
            shutil.copy2(str(clip_path), str(dest))
        media_list.append({
            "clip_id": f"clip{i+1:02d}", "file_name": clip_name,
            "order": i, "path": str(dest if dest.exists() else clip_path),
            "job_input_path": str(dest if dest.exists() else clip_path),
        })
    write_json(ctx.work_dir / "media" / "media_manifest.json", {
        "schema_version": "2.0", "job_id": ctx.job_id,
        "created_at": now_iso(),
        "input_order": ctx.clips,
        "assets": media_list,
    })
    print(f"PROGRESS:10 Media ingested {len(media_list)} clips")
    return {"media_count": len(media_list), "files": media_list}


def step03_clip_analysis(ctx):
    manifest = read_json(ctx.work_dir / "media" / "media_manifest.json")
    analysis = []
    for asset in manifest["assets"]:
        clip_path = Path(asset["job_input_path"] or asset["path"])
        info = probe_media(clip_path)
        asset["duration"] = info.get("duration", 0)
        asset["width"] = info.get("width", 0)
        asset["height"] = info.get("height", 0)
        asset["codec"] = info.get("codec", "")
        asset["has_audio"] = info.get("has_audio", False)
        clip_id = asset["clip_id"]
        write_json(ctx.work_dir / "analysis" / f"{clip_id}_analysis.json", {
            "job_id": ctx.job_id, "clip_id": clip_id,
            "file_name": asset["file_name"],
            "duration": info.get("duration", 0),
            "width": info.get("width", 0), "height": info.get("height", 0),
            "has_audio": info.get("has_audio", False),
            "analysis": {"usable": True},
        })
        analysis.append(asset)
    write_json(ctx.work_dir / "media" / "media_manifest.json", manifest)
    print(f"PROGRESS:15 Clip analysis complete")
    return {"clips": analysis}


def step04_asr_transcription(ctx):
    manifest = read_json(ctx.work_dir / "media" / "media_manifest.json")
    all_segments = []
    for asset in manifest["assets"]:
        clip_path = Path(asset["job_input_path"] or asset["path"])
        segments = _transcribe_with_faster_whisper(clip_path)
        for seg in segments:
            seg["clip_id"] = asset["clip_id"]
        all_segments.extend(segments)
        write_json(ctx.work_dir / "asr" / f"{asset['clip_id']}_asr.json", {
            "schema_version": "2.0", "job_id": ctx.job_id,
            "clip_id": asset["clip_id"], "segments": segments,
        })
    write_json(ctx.work_dir / "asr" / "full_transcript.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "segments": all_segments,
    })
    print(f"PROGRESS:30 ASR transcription complete, {len(all_segments)} segments")
    return {"segment_count": len(all_segments)}


def step05_segment_database(ctx):
    transcript = read_json(ctx.work_dir / "asr" / "full_transcript.json")
    raw_segments = transcript["segments"]
    segments = []
    for i, seg in enumerate(raw_segments):
        segments.append({
            "segment_id": f"seg_{i:04d}", "clip_id": seg["clip_id"],
            "source_start": seg["start"], "source_end": seg["end"],
            "text": seg["text"],
        })
    merged = _merge_segments(segments, 0.35)
    write_json(ctx.work_dir / "segments" / "segments.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "segments": merged,
    })
    print(f"PROGRESS:40 Segment database built, {len(merged)} segments")
    return {"segment_count": len(merged)}


def step06_cut_candidate_detection(ctx):
    segments = read_json(ctx.work_dir / "segments" / "segments.json")["segments"]
    candidates = []
    transcript = read_json(ctx.work_dir / "asr" / "full_transcript.json", {"segments": []})["segments"]
    for seg_a, seg_b in zip(transcript, transcript[1:]):
        gap = seg_b["start"] - seg_a["end"]
        if (seg_a["clip_id"] == seg_b["clip_id"] and -0.25 <= gap <= 1.2
                and _is_aborted_repeat(seg_a.get("text", ""), seg_b.get("text", ""))):
            candidates.append({
                "candidate_id": f"cut_{len(candidates):04d}",
                "clip_id": seg_a["clip_id"],
                "source_start": seg_a["start"],
                "source_end": seg_a["end"],
                "confidence": 0.95,
                "reason": "Aborted repeated phrase before a more complete restatement",
            })
    for i, seg_a in enumerate(segments):
        for j, seg_b in enumerate(segments):
            if i >= j or seg_a["clip_id"] == seg_b["clip_id"]:
                continue
            similarity = _text_similarity(seg_a["text"], seg_b["text"])
            if similarity >= 0.85:
                candidates.append({
                    "candidate_id": f"cut_{len(candidates):04d}",
                    "clip_id": seg_b["clip_id"],
                    "source_start": seg_b["source_start"],
                    "source_end": seg_b["source_end"],
                    "confidence": round(similarity, 3),
                    "reason": f"Duplicate of {seg_a['segment_id']}",
                })
    write_json(ctx.work_dir / "cuts" / "cut_candidates.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "candidates": candidates,
    })
    print(f"PROGRESS:50 Cut candidates detected, {len(candidates)}")
    return {"candidate_count": len(candidates)}


def step07_cut_plan_generation(ctx):
    candidates = read_json(ctx.work_dir / "cuts" / "cut_candidates.json")["candidates"]
    plan = sorted(candidates, key=lambda c: c["confidence"], reverse=True)
    final_plan = _remove_overlapping_cuts(plan)
    write_json(ctx.work_dir / "cuts" / "cut_plan.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "cuts": final_plan,
    })
    print(f"PROGRESS:55 Cut plan generated, {len(final_plan)} cuts")
    return {"cut_count": len(final_plan)}


def step08_cut_plan_confirmation(ctx):
    plan = read_json(ctx.work_dir / "cuts" / "cut_plan.json")
    confirmed = plan.get("cuts", [])
    write_json(ctx.work_dir / "cuts" / "confirmed_cut_plan.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "cuts": confirmed,
    })
    print(f"PROGRESS:60 Cut plan confirmed, {len(confirmed)} cuts")
    return {"confirmed_count": len(confirmed)}


def step09_timeline_building(ctx):
    manifest = read_json(ctx.work_dir / "media" / "media_manifest.json")
    confirmed = read_json(ctx.work_dir / "cuts" / "confirmed_cut_plan.json", {"cuts": []})
    confirmed_cuts = confirmed.get("cuts", [])
    timeline = []
    target_time = 0.25  # start padding
    for asset in manifest["assets"]:
        clip_path = Path(asset["job_input_path"] or asset["path"])
        duration = asset.get("duration", 0)
        if duration <= 0:
            info = probe_media(clip_path)
            duration = info.get("duration", 0)
        clip_cuts = [c for c in confirmed_cuts if c["clip_id"] == asset["clip_id"]]
        cut_ranges = [(c["source_start"], c["source_end"]) for c in clip_cuts]
        remaining = subtract_ranges([(0, duration)], cut_ranges)
        for start, end in remaining:
            seg_duration = end - start
            if seg_duration < 0.5:
                continue
            timeline.append({
                "timeline_item_id": f"tl_{len(timeline):04d}",
                "clip_id": asset["clip_id"], "clip_order": asset["order"] + 1,
                "file_name": asset["file_name"],
                "source_path": str(clip_path),
                "source_start": start, "source_end": end,
                "target_start": target_time, "target_end": target_time + seg_duration,
            })
            target_time += seg_duration
    total_duration = target_time + 0.25  # end padding
    write_json(ctx.work_dir / "timeline" / "timeline.json", {
        "schema_version": "2.0", "job_id": ctx.job_id,
        "input_order": ctx.clips, "items": timeline,
        "total_duration": total_duration,
    })
    print(f"PROGRESS:65 Timeline built, {len(timeline)} items, {total_duration:.1f}s total")
    return {"items": len(timeline), "total_duration": total_duration}


def step10_subtitle_remap(ctx):
    timeline = read_json(ctx.work_dir / "timeline" / "timeline.json")
    transcript = read_json(ctx.work_dir / "asr" / "full_transcript.json")
    raw_transcript = transcript["segments"]
    subtitles = []
    for tl_item in timeline["items"]:
        for seg in raw_transcript:
            if seg["clip_id"] != tl_item["clip_id"]:
                continue
            ov = overlap(tl_item["source_start"], tl_item["source_end"], seg["start"], seg["end"])
            if ov > 0:
                offset = tl_item["target_start"] - tl_item["source_start"]
                subtitles.append({
                    "subtitle_id": f"sub_{len(subtitles):04d}",
                    "clip_id": seg["clip_id"],
                    "timeline_item_id": tl_item["timeline_item_id"],
                    "start": round(seg["start"] + offset, 3),
                    "end": round(seg["end"] + offset, 3),
                    "text": seg["text"],
                    "mapped_from_source": [seg["start"], seg["end"]],
                    "raw_text": seg["text"],
                })
    subtitles.sort(key=lambda s: s["start"])
    # Normalize
    normalized, report = normalize_subtitle_items(subtitles)
    write_json(ctx.work_dir / "subtitles" / "subtitles.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "subtitles": normalized,
    })
    write_json(ctx.work_dir / "subtitles" / "subtitle_raw.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "subtitles": subtitles,
    })
    write_json(ctx.work_dir / "subtitles" / "subtitle_normalized.json", {
        "schema_version": "2.0", "job_id": ctx.job_id, "subtitles": normalized,
    })
    write_json(ctx.work_dir / "subtitles" / "subtitle_normalization_report.json", report)
    print(f"PROGRESS:75 Subtitle remap complete, {len(normalized)} subtitles")
    return {"subtitle_count": len(normalized)}


def step11_render_no_subtitle(ctx):
    timeline = read_json(ctx.work_dir / "timeline" / "timeline.json")
    items = timeline.get("items", [])
    if not items:
        raise RuntimeError("No timeline items to render")
    output = ctx.output_dir / "final_no_subtitle.mp4"
    cmd = [ffmpeg(), "-y"]
    filters = []
    concat_inputs = []
    for index, item in enumerate(items):
        clip_path = _find_clip_path(ctx, item["clip_id"])
        cmd.extend(["-i", str(clip_path)])
        start = item["source_start"]
        end = item["source_end"]
        filters.append(f"[{index}:v]trim=start={start}:end={end},setpts=PTS-STARTPTS[v{index}]")
        filters.append(f"[{index}:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{index}]")
        concat_inputs.append(f"[v{index}][a{index}]")
    filters.append(f"{''.join(concat_inputs)}concat=n={len(items)}:v=1:a=1[outv][outa]")
    cmd.extend(["-filter_complex", ";".join(filters),
           "-map", "[outv]", "-map", "[outa]",
           "-c:v", "libx264", "-c:a", "aac",
           "-pix_fmt", "yuv420p", "-crf", "23",
           str(output)])
    result = run_cmd(cmd, timeout=600)
    if result.returncode != 0 or not output.exists():
        raise RuntimeError(f"Render failed: {result.stderr}")
    print(f"PROGRESS:85 No-subtitle render complete")
    return {"output": str(output), "size": output.stat().st_size}


def step12_export_subtitles(ctx):
    subtitles_data = read_json(ctx.work_dir / "subtitles" / "subtitles.json")
    items = subtitles_data.get("subtitles", subtitles_data if isinstance(subtitles_data, list) else [])
    if not items:
        items = read_json(ctx.work_dir / "subtitles" / "subtitle_raw.json", {}).get("subtitles", [])
    srt_items = [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in items]
    srt_path = ctx.work_dir / "subtitles" / "subtitle_draft.srt"
    ass_path = ctx.work_dir / "subtitles" / "subtitle_draft.ass"
    write_srt(srt_path, srt_items)
    write_ass(ass_path, srt_items)
    # Also write subtitle_draft.json for frontend (flat list format)
    write_json(ctx.work_dir / "subtitles" / "subtitle_draft.json", srt_items)
    print(f"PROGRESS:90 Subtitles exported")
    return {"srt": str(srt_path), "ass": str(ass_path)}


def step13_render_with_subtitle(ctx):
    video = ctx.output_dir / "final_no_subtitle.mp4"
    if not video.exists():
        raise FileNotFoundError(str(video))
    ass = ctx.work_dir / "subtitles" / "subtitle_draft.ass"
    if not ass.exists():
        raise FileNotFoundError(str(ass))
    result = burn_subtitles(video, ass, ctx.output_dir / "final_with_subtitle.mp4")
    # Also copy as final.mp4 for frontend compatibility
    shutil.copy2(str(ctx.output_dir / "final_with_subtitle.mp4"),
                 str(ctx.output_dir / "final.mp4"))
    print(f"PROGRESS:95 Subtitle render complete")
    return result


def step14_quality_check(ctx):
    checks = []
    for name in ["final.mp4", "final_with_subtitle.mp4", "final_no_subtitle.mp4"]:
        path = ctx.output_dir / name
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        checks.append({
            "name": f"{name}_exists",
            "passed": exists and size > 10000,
            "detail": f"size={size}" if exists else "missing",
        })
    sub_path = ctx.work_dir / "subtitles" / "subtitle_draft.srt"
    checks.append({
        "name": "subtitles_exist",
        "passed": sub_path.exists(),
        "detail": str(sub_path) if sub_path.exists() else "missing",
    })
    timeline_path = ctx.work_dir / "timeline" / "timeline.json"
    checks.append({
        "name": "timeline_exists",
        "passed": timeline_path.exists(),
        "detail": str(timeline_path) if timeline_path.exists() else "missing",
    })
    all_passed = all(c["passed"] for c in checks)
    write_json(ctx.output_dir / "quality_check.json", {"checks": checks, "passed": all_passed})
    print(f"PROGRESS:97 Quality check: {'passed' if all_passed else 'FAILED'}")
    return {"checks": checks, "passed": all_passed}


def step15_final_report(ctx):
    report = {
        "job_id": ctx.job_id, "created_at": now_iso(),
        "clips_count": len(ctx.clips),
        "success": True,
    }
    timeline = read_json(ctx.work_dir / "timeline" / "timeline.json", {})
    report["total_duration"] = timeline.get("total_duration", 0)
    report["timeline_items"] = len(timeline.get("items", []))
    subtitles = read_json(ctx.work_dir / "subtitles" / "subtitles.json", {})
    sub_list = subtitles.get("subtitles", []) if isinstance(subtitles, dict) else subtitles
    report["subtitle_count"] = len(sub_list)
    write_json(ctx.output_dir / "report.json", report)
    print(f"PROGRESS:100 Final report generated")
    return report
