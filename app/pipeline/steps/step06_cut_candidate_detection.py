from app.pipeline.core.workflow import PipelineContext
from app.pipeline.steps.duplicate_detector import run_duplicate_detection


def run(ctx: PipelineContext):
    return run_duplicate_detection(ctx)
