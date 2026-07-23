from app.pipeline.core.workflow import PipelineContext, step09_timeline_building


def run(ctx: PipelineContext):
    return step09_timeline_building(ctx)
