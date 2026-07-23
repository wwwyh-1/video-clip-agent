from app.pipeline.core.workflow import PipelineContext, step04_asr_transcription


def run(ctx: PipelineContext):
    return step04_asr_transcription(ctx)
