from app.pipeline.core.workflow import PipelineContext, step10_subtitle_remap


def run(ctx: PipelineContext):
    return step10_subtitle_remap(ctx)
