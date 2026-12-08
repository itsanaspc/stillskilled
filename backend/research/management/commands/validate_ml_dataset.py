from research.pipeline.cli import PipelineCommand


class Command(PipelineCommand):
    help = "Validate an eligible export or recheck a prepared package against its original export."
    operation = "validate"
