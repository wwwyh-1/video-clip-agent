from app.pipeline.core.workflow import PipelineContext, step12_export_subtitles


def run(ctx: PipelineContext):
    return step12_export_subtitles(ctx)
