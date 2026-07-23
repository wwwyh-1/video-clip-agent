from app.pipeline.core.workflow import PipelineContext, step05_segment_database


def run(ctx: PipelineContext):
    return step05_segment_database(ctx)
