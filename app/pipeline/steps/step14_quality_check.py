from app.pipeline.core.workflow import PipelineContext, step14_quality_check


def run(ctx: PipelineContext):
    return step14_quality_check(ctx)
