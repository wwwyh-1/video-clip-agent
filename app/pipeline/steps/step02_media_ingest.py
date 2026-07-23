from app.pipeline.core.workflow import PipelineContext, step02_media_ingest


def run(ctx: PipelineContext):
    return step02_media_ingest(ctx)
