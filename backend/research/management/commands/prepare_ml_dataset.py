from research.pipeline.cli import PipelineCommand


class Command(PipelineCommand):
    help = "Prepare a verified Phase 6.2 research dataset without fitting any transformations."
    operation = "prepare"
