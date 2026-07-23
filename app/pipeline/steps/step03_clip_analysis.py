from app.pipeline.core.workflow import PipelineContext, step03_clip_analysis


def run(ctx: PipelineContext):
    return step03_clip_analysis(ctx)
