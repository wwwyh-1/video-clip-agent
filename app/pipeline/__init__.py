from __future__ import annotations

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

__all__ = ["PIPELINE_STEPS"]
