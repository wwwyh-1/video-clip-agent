from __future__ import annotations

import json

from app.pipeline.core.workflow import PipelineContext


MAX_TOTAL_DELETE_RATIO = 0.20
MAX_CLIP_DELETE_RATIO = 0.30


def _duration(item):
    return max(0.0, float(item["source_end"]) - float(item["source_start"]))


def run(ctx: PipelineContext):
    candidates = json.loads((ctx.work_dir / "cuts" / "cut_candidates.json").read_text(encoding="utf-8")).get("candidates", [])
    manifest_path = ctx.work_dir / "media" / "media_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"assets": []}
    clip_duration = {a.get("clip_id", ""): float(a.get("duration", 0) or 0) for a in manifest.get("assets", [])}
    total_duration = sum(clip_duration.values())
    accepted, rejected = [], []
    deleted_by_clip: dict[str, float] = {}
    total_deleted = 0.0
    occupied: dict[str, list[tuple[float, float]]] = {}
    for item in sorted(candidates, key=lambda c: c.get("confidence", 0), reverse=True):
        reason = None
        if item.get("duplicate_status") != "strong_duplicate" or not item.get("safe_to_remove"):
            reason = "possible_or_unsafe"
        clip_id = item.get("clip_id", "")
        start, end = float(item.get("source_start", 0)), float(item.get("source_end", 0))
        duration = max(0.0, end - start)
        if duration <= 0:
            reason = "invalid_range"
        if any(max(start, a) < min(end, b) for a, b in occupied.get(clip_id, [])):
            reason = "overlapping_candidate"
        clip_limit = clip_duration.get(clip_id, 0) * MAX_CLIP_DELETE_RATIO
        if clip_limit and deleted_by_clip.get(clip_id, 0) + duration > clip_limit:
            reason = "clip_delete_ratio_limit"
        if total_duration and total_deleted + duration > total_duration * MAX_TOTAL_DELETE_RATIO:
            reason = "total_delete_ratio_limit"
        if reason:
            rejected.append({**item, "plan_rejection_reason": reason})
            continue
        cut = {"candidate_id": item["candidate_id"], "clip_id": clip_id,
               "source_start": start, "source_end": end,
               "confidence": item["confidence"], "reason": item["reason"],
               "duplicate_id": item["duplicate_id"], "recommended_keep": item["recommended_keep"],
               "recommended_remove": item["recommended_remove"]}
        accepted.append(cut)
        occupied.setdefault(clip_id, []).append((start, end))
        deleted_by_clip[clip_id] = deleted_by_clip.get(clip_id, 0) + duration
        total_deleted += duration
    payload = {"schema_version": "2.0", "job_id": ctx.job_id, "cuts": accepted,
               "dedup_stats": {"candidate_count": len(candidates), "accepted_count": len(accepted),
                               "rejected_count": len(rejected), "delete_duration": round(total_deleted, 3),
                               "delete_ratio": round(total_deleted / total_duration, 4) if total_duration else 0,
                               "rejected": rejected}}
    (ctx.work_dir / "cuts" / "cut_plan.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"PROGRESS:55 Dedup cut plan generated, accepted={len(accepted)}, rejected={len(rejected)}, duration={total_deleted:.2f}s")
    return {"cut_count": len(accepted), "rejected_count": len(rejected),
            "delete_duration": round(total_deleted, 3), "delete_ratio": payload["dedup_stats"]["delete_ratio"]}
