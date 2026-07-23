from __future__ import annotations

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path


FILLERS = ("嗯", "啊", "呃", "那个", "就是", "然后然后", "那么那么")
RESTART_CUES = ("不对", "重来", "再来一次", "刚才说错", "重新说", "说错了")


@dataclass(frozen=True)
class Window:
    clip_id: str
    clip_order: int
    ids: tuple[str, ...]
    start: float
    end: float
    text: str
    position: int


def normalize_text(text: str, remove_fillers: bool = False) -> str:
    text = (text or "").lower()
    text = re.sub(r"(?<![a-z])([0-9]+)[\.。]0+(?![0-9])", r"\1", text)
    text = re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", text)
    if remove_fillers:
        for word in FILLERS:
            text = text.replace(word, "")
    return text


def text_signals(left: str, right: str) -> dict:
    a, b = normalize_text(left), normalize_text(right)
    af, bf = normalize_text(left, True), normalize_text(right, True)
    if not a or not b:
        return {"similarity": 0.0, "containment": 0.0, "prefix": 0.0, "suffix": 0.0}
    similarity = max(SequenceMatcher(None, a, b).ratio(), SequenceMatcher(None, af, bf).ratio())
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    blocks = SequenceMatcher(None, short, long).get_matching_blocks()
    containment = sum(block.size for block in blocks) / max(1, len(short))
    prefix_len = 0
    for left, right in zip(a, b):
        if left != right:
            break
        prefix_len += 1
    suffix_len = 0
    for left, right in zip(reversed(a), reversed(b)):
        if left != right:
            break
        suffix_len += 1
    prefix = prefix_len / max(1, min(len(a), len(b)))
    suffix = suffix_len / max(1, min(len(a), len(b)))
    if short in long:
        containment = 1.0
    return {"similarity": round(similarity, 4), "containment": round(containment, 4),
            "prefix": round(prefix, 4), "suffix": round(suffix, 4)}


def quality_score(window: Window) -> tuple[float, dict]:
    text = window.text.strip()
    compact = normalize_text(text)
    filler_count = sum(text.count(word) for word in FILLERS)
    restart = any(cue in text for cue in RESTART_CUES)
    repetition = len(re.findall(r"(.{2,6})\1", compact))
    duration = max(0.1, window.end - window.start)
    chars_per_second = len(compact) / duration
    completeness = min(1.0, len(compact) / 18.0)
    fluency = max(0.0, 1.0 - filler_count * 0.12 - repetition * 0.16)
    pace = 1.0 if 1.2 <= chars_per_second <= 8.0 else 0.65
    score = completeness * 0.45 + fluency * 0.35 + pace * 0.20 - (0.45 if restart else 0.0)
    evidence = {"completeness": round(completeness, 3), "fluency": round(fluency, 3),
                "pace": round(pace, 3), "filler_count": filler_count,
                "restart_cue": restart, "quality_score": round(score, 3)}
    return score, evidence


def _windows(segments: list[dict], clip_order: dict[str, int], max_size: int = 3) -> list[Window]:
    grouped: dict[str, list[tuple[int, dict]]] = {}
    for index, seg in enumerate(segments):
        grouped.setdefault(seg.get("clip_id", ""), []).append((index, seg))
    result = []
    for clip_id, values in grouped.items():
        values.sort(key=lambda item: float(item[1].get("start", item[1].get("source_start", 0))))
        for pos in range(len(values)):
            for size in range(1, max_size + 1):
                chunk = values[pos: pos + size]
                if len(chunk) != size:
                    continue
                first, last = chunk[0][1], chunk[-1][1]
                start = float(first.get("start", first.get("source_start", 0)))
                end = float(last.get("end", last.get("source_end", 0)))
                if end <= start or end - start > 20:
                    continue
                ids = tuple(str(seg.get("segment_id", f"asr_{idx:04d}")) for idx, seg in chunk)
                text = "".join(str(seg.get("text", "")).strip() for _, seg in chunk)
                if normalize_text(text):
                    result.append(Window(clip_id, clip_order.get(clip_id, 999), ids, start, end, text, pos))
    return result


def _relation(a: Window, b: Window, durations: dict[str, float]) -> str | None:
    if a.clip_id == b.clip_id:
        gap = b.start - a.end
        return "same_clip_nearby" if a.position < b.position and -0.3 <= gap <= 8.0 else None
    if b.clip_order != a.clip_order + 1:
        return None
    tail = durations.get(a.clip_id, a.end) - a.end
    return "adjacent_clip_tail_head" if tail <= 20 and b.start <= 20 else None


def _choose_versions(a: Window, b: Window, signals: dict, relation: str) -> tuple[Window, Window, dict, dict]:
    qa, ea = quality_score(a)
    qb, eb = quality_score(b)
    la, lb = len(normalize_text(a.text)), len(normalize_text(b.text))
    if any(cue in a.text for cue in RESTART_CUES) and qb >= qa - 0.15:
        return b, a, eb, ea
    if signals["containment"] >= 0.94 and abs(la - lb) >= 3:
        return (b, a, eb, ea) if lb > la else (a, b, ea, eb)
    if qb > qa + 0.08:
        return b, a, eb, ea
    if qa > qb + 0.08:
        return a, b, ea, eb
    # 质量接近时，同片重说保留后版；跨片完全相同优先保留前版以减少跳切。
    return (b, a, eb, ea) if relation == "same_clip_nearby" else (a, b, ea, eb)


def detect_duplicates(segments: list[dict], clip_order: dict[str, int], durations: dict[str, float]) -> list[dict]:
    windows = _windows(segments, clip_order)
    pairs: list[dict] = []
    seen: set[tuple] = set()
    for i, a in enumerate(windows):
        for b in windows[i + 1:]:
            relation = _relation(a, b, durations)
            if not relation:
                continue
            # 不比较存在 segment 交集的窗口，避免把自身窗口判重。
            if a.clip_id == b.clip_id and set(a.ids) & set(b.ids):
                continue
            signals = text_signals(a.text, b.text)
            len_a, len_b = len(normalize_text(a.text)), len(normalize_text(b.text))
            if min(len_a, len_b) < 4:
                continue
            restart = any(cue in a.text for cue in RESTART_CUES)
            exact = signals["similarity"] >= 0.94 and signals["containment"] >= 0.94
            contained = signals["containment"] >= 0.94 and max(signals["prefix"], signals["suffix"]) >= 0.72
            fuzzy_completion = (relation == "same_clip_nearby" and b.start - a.end <= 1.5
                                and len_b >= len_a + 3 and signals["containment"] >= 0.86
                                and signals["prefix"] >= 0.55)
            strong_restart = restart and signals["containment"] >= 0.55 and signals["prefix"] >= 0.45
            possible = signals["similarity"] >= 0.70 or signals["containment"] >= 0.78
            if not (exact or contained or fuzzy_completion or strong_restart or possible):
                continue
            keep, remove, keep_ev, remove_ev = _choose_versions(a, b, signals, relation)
            duplicate_type = ("restart_after_error" if strong_restart else
                              "short_contained_in_complete" if (contained or fuzzy_completion) and not exact else
                              "exact_repetition" if exact else "similar_with_new_information")
            status = "strong_duplicate" if (exact or contained or fuzzy_completion or strong_restart) else "possible_duplicate"
            confidence = (0.96 if exact else 0.93 if strong_restart else
                          0.90 if contained else 0.89 if fuzzy_completion else
                          max(signals["similarity"], signals["containment"]) * 0.86)
            safe = status == "strong_duplicate" and confidence >= 0.88
            key = (remove.clip_id, round(remove.start, 3), round(remove.end, 3))
            if key in seen:
                continue
            seen.add(key)
            pair_id = f"dup_{len(pairs)+1:04d}"
            reason = (f"保留版本质量更高或信息更完整；删除版本为{duplicate_type}。"
                      f"文本相似度={signals['similarity']:.2f}，包含度={signals['containment']:.2f}。")
            pairs.append({
                "duplicate_id": pair_id, "candidate_id": f"cut_{len(pairs):04d}",
                "source_segment_id": "+".join(a.ids), "target_segment_id": "+".join(b.ids),
                "duplicate_type": duplicate_type, "duplicate_status": status,
                "text_similarity": signals["similarity"], "containment_score": signals["containment"],
                "temporal_relation": relation, "same_clip": a.clip_id == b.clip_id,
                "adjacent_clips": relation == "adjacent_clip_tail_head",
                "confidence": round(confidence, 4),
                "recommended_keep": {"clip_id": keep.clip_id, "segment_ids": list(keep.ids),
                                     "source_start": keep.start, "source_end": keep.end, "text": keep.text},
                "recommended_remove": {"clip_id": remove.clip_id, "segment_ids": list(remove.ids),
                                       "source_start": remove.start, "source_end": remove.end, "text": remove.text},
                "clip_id": remove.clip_id, "source_start": remove.start, "source_end": remove.end,
                "reason": reason,
                "evidence": {"signals": signals, "keep_quality": keep_ev, "remove_quality": remove_ev,
                             "window_sizes": [len(a.ids), len(b.ids)]},
                "safe_to_remove": safe,
            })
    return pairs


def _read(path: Path, default: dict) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write_report(ctx, candidates: list[dict]) -> None:
    report_dir = ctx.work_dir / "debug" / "duplicate"
    report_dir.mkdir(parents=True, exist_ok=True)
    strong = [c for c in candidates if c["duplicate_status"] == "strong_duplicate"]
    possible = [c for c in candidates if c["duplicate_status"] == "possible_duplicate"]
    payload = {"schema_version": "2.0", "job_id": ctx.job_id, "candidates": candidates,
               "stats": {"pair_count": len(candidates), "strong_duplicate_count": len(strong),
                         "possible_duplicate_count": len(possible)}}
    (report_dir / "duplicate_report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Duplicate Debug Report", "", f"Strong: {len(strong)}", f"Possible: {len(possible)}", ""]
    for item in candidates:
        keep, remove = item["recommended_keep"], item["recommended_remove"]
        lines += [f"## 重复组 {item['duplicate_id']}", "", f"候选保留：{keep['clip_id']} "
                  f"{keep['source_start']:.2f}-{keep['source_end']:.2f} `{keep['text']}`",
                  f"候选删除：{remove['clip_id']} {remove['source_start']:.2f}-{remove['source_end']:.2f} `{remove['text']}`",
                  f"类型：{item['temporal_relation']} + {item['duplicate_type']}",
                  f"判定：{item['duplicate_status']}，置信度 {item['confidence']:.2f}",
                  f"原因：{item['reason']}", ""]
    (report_dir / "duplicate_report.md").write_text("\n".join(lines), encoding="utf-8")


def run_duplicate_detection(ctx):
    transcript = _read(ctx.work_dir / "asr" / "full_transcript.json", {"segments": []})
    manifest = _read(ctx.work_dir / "media" / "media_manifest.json", {"assets": []})
    segments = transcript.get("segments", [])
    order = {asset.get("clip_id", ""): int(asset.get("order", i)) for i, asset in enumerate(manifest.get("assets", []))}
    durations = {asset.get("clip_id", ""): float(asset.get("duration", 0) or 0) for asset in manifest.get("assets", [])}
    candidates = detect_duplicates(segments, order, durations)
    cuts_dir = ctx.work_dir / "cuts"; cuts_dir.mkdir(parents=True, exist_ok=True)
    duplicates_dir = ctx.work_dir / "duplicates"; duplicates_dir.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": "2.0", "job_id": ctx.job_id, "candidates": candidates}
    (cuts_dir / "cut_candidates.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (duplicates_dir / "duplicate_result.json").write_text(json.dumps(
        {"schema_version": "2.0", "job_id": ctx.job_id, "pairs": candidates}, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_report(ctx, candidates)
    strong = sum(c["duplicate_status"] == "strong_duplicate" for c in candidates)
    possible = sum(c["duplicate_status"] == "possible_duplicate" for c in candidates)
    print(f"PROGRESS:50 Duplicate detection complete, strong={strong}, possible={possible}")
    return {"candidate_count": len(candidates), "strong_duplicate_count": strong,
            "possible_duplicate_count": possible}
