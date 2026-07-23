from app.pipeline.core.workflow import PipelineContext, step15_final_report


def run(ctx: PipelineContext):
    return step15_final_report(ctx)
