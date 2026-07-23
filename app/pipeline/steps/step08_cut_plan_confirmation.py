from app.pipeline.core.workflow import PipelineContext, step08_cut_plan_confirmation


def run(ctx: PipelineContext):
    return step08_cut_plan_confirmation(ctx)
