from __future__ import annotations

import argparse
import importlib
import json
import sys
import traceback
from pathlib import Path
from typing import Any

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.pipeline.core.workflow import create_context, step12_export_subtitles


PIPELINE_STEPS = [
    ("01_create_job", "app.pipeline.steps.step01_create_job", "run"),
    ("02_media_ingest", "app.pipeline.steps.step02_media_ingest", "run"),
    ("03_clip_analysis", "app.pipeline.steps.step03_clip_analysis", "run"),
    ("04_asr_transcription", "app.pipeline.steps.step04_asr_transcription", "run"),
    ("05_segment_database", "app.pipeline.steps.step05_segment_database", "run"),
    ("06_cut_candidate_detection", "app.pipeline.steps.step06_cut_candidate_detection", "run"),
    ("07_cut_plan_generation", "app.pipeline.steps.step07_cut_plan_generation", "run"),
    ("08_cut_plan_confirmation", "app.pipeline.steps.step08_cut_plan_confirmation", "run"),
    ("09_timeline_building", "app.pipeline.steps.step09_timeline_building", "run"),
    ("10_subtitle_remap", "app.pipeline.steps.step10_subtitle_remap", "run"),
    ("12_export_subtitles", "app.pipeline.steps.step12_export_subtitles", "run"),
    ("11_render_no_subtitle", "app.pipeline.steps.step11_render_no_subtitle", "run"),
    ("13_render_with_subtitle", "app.pipeline.steps.step13_render_with_subtitle", "run"),
    ("14_quality_check", "app.pipeline.steps.step14_quality_check", "run"),
    ("15_final_report", "app.pipeline.steps.step15_final_report", "run"),
]


def run_pipeline(
    input_dir: str | None = None,
    use_regression_inputs: bool = False,
    job_id: str | None = None,
    from_step: str | None = None,
    to_step: str | None = None,
) -> dict[str, Any]:
    ctx = create_context(input_dir=input_dir, use_regression_inputs=use_regression_inputs, job_id=job_id)
    results: dict[str, Any] = {"job_id": ctx.job_id, "job_dir": str(ctx.job_dir), "steps": {}}
    started = from_step is None
    for step_name, module_name, function_name in PIPELINE_STEPS:
        if not started:
            started = step_name == from_step
            if not started:
                continue
        print(f"[pipeline] {step_name}")
        module = importlib.import_module(module_name)
        func = getattr(module, function_name)
        try:
            payload = func(ctx)
            if step_name == "10_subtitle_remap":
                step12_export_subtitles(ctx)
            results["steps"][step_name] = {"success": True, "summary": _summarize(payload)}
        except Exception as exc:
            results["steps"][step_name] = {"success": False, "error": str(exc)}
            print(traceback.format_exc())
            break
        if to_step and step_name == to_step:
            break
    results["success"] = all(step.get("success") for step in results["steps"].values()) and bool(results["steps"])

    # Update job.json with final status
    from app.pipeline.core.workflow import write_json, now_iso
    job_json_path = ctx.job_dir / "job.json"
    if job_json_path.exists():
        job_info = json.loads(job_json_path.read_text(encoding="utf-8"))
    else:
        job_info = {"job_id": ctx.job_id}
    job_info["status"] = "completed" if results["success"] else "failed"
    job_info["completed_at"] = now_iso()
    if not results["success"]:
        failed_steps = [k for k, v in results["steps"].items() if not v.get("success")]
        job_info["error"] = f"Steps failed: {failed_steps}"
    write_json(job_json_path, job_info)

    return results


def _summarize(payload: Any) -> Any:
    if isinstance(payload, dict):
        keys = list(payload.keys())[:8]
        return {key: payload[key] for key in keys if key in payload}
    return str(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="视频剪辑流水线执行器")
    parser.add_argument("--input_dir", default=None)
    parser.add_argument("--job_id", default=None)
    parser.add_argument("--use_regression_inputs", action="store_true")
    parser.add_argument("--from", dest="from_step", default=None)
    parser.add_argument("--to", dest="to_step", default=None)
    args = parser.parse_args()
    result = run_pipeline(
        input_dir=args.input_dir,
        use_regression_inputs=args.use_regression_inputs or args.input_dir is None,
        job_id=args.job_id,
        from_step=args.from_step,
        to_step=args.to_step,
    )
    print(f"[pipeline] job_id={result['job_id']}")
    print(f"[pipeline] success={result['success']}")
    raise SystemExit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
