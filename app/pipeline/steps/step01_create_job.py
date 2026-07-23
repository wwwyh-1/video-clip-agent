from app.pipeline.core.workflow import PipelineContext, step01_create_job


def run(ctx: PipelineContext):
    return step01_create_job(ctx)
